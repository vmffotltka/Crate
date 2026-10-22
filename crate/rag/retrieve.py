"""근거 검색 및 병합 (F2006, F2014).

- 선택한 항목의 메타데이터 청크는 검색 없이 ID 로 꺼내 항상 근거 1번에 넣는다.
- 외부 문서 청크는 그 항목으로 범위를 좁혀(item_id 필터) 질문과의 의미 유사도로 검색한다.
- 앨범 범위와 인물(아티스트 · 프로듀서) 범위를 따로 검색해, 인물 청크에는 거리 보정(entity_penalty)을 더해 합친다.
- search_type 이 "mmr" 이면 fetch_k 건을 넉넉히 가져와 다양성 기준으로 top_k 건을 고른다.
- 두 결과를 합치고 ID · 본문 중복을 제거한 뒤 번호를 붙인다.
"""
import math

from crate.core import llm
from crate.core.config import settings
from crate.data_prep import domain
from crate.rag.evidence import Evidence, build_evidence
from crate.vectorstore import store


def _in(scopes: list[str]) -> dict:
    return {"item_id": scopes[0]} if len(scopes) == 1 else {"item_id": {"$in": scopes}}


def scope_filter(item_id: str) -> dict:
    """앨범 범위 + 그 앨범 아티스트 · 프로듀서의 엔티티 문서 범위."""
    return _in(domain.search_scopes(item_id))


def _query(vector: list[float], where: dict, n: int) -> list[dict]:
    """한 범위에서 질문 벡터와 가까운 청크 n개 (cosine 거리 · 임베딩 포함). 범위가 비어 있으면 []."""
    col = store.raw_collection("docs")
    if col is None or n <= 0 or store.count("docs", where=where) == 0:
        return []
    res = col.query(query_embeddings=[vector], n_results=n, where=where,
                    include=["documents", "metadatas", "distances", "embeddings"])
    return [
        {"id": i, "content": d, "metadata": m or {}, "distance": dist, "embedding": list(e)}
        for i, d, m, dist, e in zip(res["ids"][0], res["documents"][0], res["metadatas"][0],
                                    res["distances"][0], res["embeddings"][0])
    ]


def _cos(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def _mmr(cands: list[dict], k: int, lambda_mult: float) -> list[dict]:
    """MMR: 질문 관련도(λ)와 이미 고른 근거와의 유사도(1-λ)를 저울질해 하나씩 고른다 (F2014).
    관련도는 인물 문서 보정을 반영한 거리(1 - distance)를 쓴다."""
    picked, rest = [], list(cands)
    while rest and len(picked) < k:
        def score(c):
            redundancy = max((_cos(c["embedding"], p["embedding"]) for p in picked), default=0.0)
            return lambda_mult * (1 - c["distance"]) - (1 - lambda_mult) * redundancy
        best = max(rest, key=score)
        picked.append(best)
        rest.remove(best)
    return picked


def _candidates(item_id: str, vector: list[float], n: int, scopes: list[str] | None = None) -> list[dict]:
    """검색문 하나에 대한 후보: 앨범 범위와 인물 범위를 따로 검색해 합친다 (가까운 순).

    인물 문서(아티스트 · 프로듀서 위키)는 길고 한국어판이 많아, 한국어 앨범 질문에서도 영어 앨범 문서보다
    가깝게 나오는 일이 잦다(예: "Ready to Die 의 레이블은?" → 비기 일대기의 사후 앨범 섹션).
    그래서 인물 청크의 거리에 entity_penalty 를 더해 앨범 문서를 앞세운다. 인물 자체를 묻는 질문에서는
    인물 청크가 0.1 이상 더 가까워 보정 뒤에도 앞에 온다."""
    scopes = scopes or domain.search_scopes(item_id)   # 첫 범위가 주 범위, 나머지는 거리 보정 대상
    cands = _query(vector, {"item_id": scopes[0]}, n)
    if len(scopes) > 1:
        penalty = settings()["retrieval"].get("entity_penalty", 0.0)
        cands += [{**c, "distance": c["distance"] + penalty} for c in _query(vector, _in(scopes[1:]), n)]
    return sorted(cands, key=lambda c: c["distance"])


RRF_K = 60  # 순위 융합(Reciprocal Rank Fusion) 상수: 1 / (K + 순위)


def _lexical(item_id: str, keywords: list[str], vectors: list[list[float]], n: int) -> list[dict]:
    """어휘 검색: 앨범 범위 문서 중 고유명사(프롬프트 1 의 keywords)가 글자 그대로 들어 있는 청크.

    MusicBrainz 수록곡 청크("6. Memory Lane | 프로듀서: DJ Premier …")처럼 짧은 레코드가 나열된 글은 임베딩이
    질문과 잘 맞지 않아 의미 검색에서 자주 밀린다. 이름이 그대로 들어 있는지로 한 번 더 찾는다.
    순위: 맞은 고유명사 종류 수 → 구조형 레코드(MusicBrainz) 우선 → 등장 횟수 → 질문과의 거리.
    위키 본문은 의미 검색으로도 잘 걸리므로, 어휘 검색 몫은 의미 검색이 놓치는 레코드에 먼저 준다.
    인물 문서도 의미 검색으로 충분히 걸리므로 앨범 범위만 본다. 아포스트로피(' ’)는 두 표기 모두 찾는다."""
    variants = {k: list(dict.fromkeys([k, k.replace("'", "’"), k.replace("’", "'")])) for k in keywords if k.strip()}
    keys = [v for vs in variants.values() for v in vs]
    col = store.raw_collection("docs")
    if not keys or col is None:
        return []
    where_doc = {"$contains": keys[0]} if len(keys) == 1 else {"$or": [{"$contains": k} for k in keys]}
    res = col.get(where={"item_id": item_id}, where_document=where_doc,
                  include=["documents", "metadatas", "embeddings"])
    hits = []
    for i, d, m, e in zip(res["ids"], res["documents"], res["metadatas"], res["embeddings"]):
        e = list(e)
        distance = min(1 - _cos(v, e) for v in vectors)
        kinds = sum(1 for vs in variants.values() if any(v in d for v in vs))
        count = sum(d.count(v) for v in keys)
        structured = (m or {}).get("source_type") == "musicbrainz"
        hits.append({"id": i, "content": d, "metadata": m or {}, "distance": distance, "embedding": e,
                     "_rank": (-kinds, not structured, -count, distance)})
    return sorted(hits, key=lambda c: c["_rank"])[:n]


def search_docs_multi(item_id: str, queries: list[str], top_k: int | None = None, search_type: str | None = None,
                      fusion: str | None = None, keywords: list[str] | None = None,
                      scopes: list[str] | None = None) -> list[dict]:
    """여러 검색문(한국어 질문 + 영어 검색문)으로 검색해 합친다 (교차 언어 검색 보완: 문서 대부분이 영어).

    fusion
    - "min": 청크마다 검색문들 중 가장 가까운 거리를 점수로 쓴다. 영어 문서는 영어 검색문과의 거리(0.2 ~ 0.35)가
             한국어 질문과의 거리(0.6 안팎)보다 훨씬 믿을 만하므로, 잘 맞은 쪽 검색문이 순위를 정하게 된다.
    - "rrf": 검색문별 순위를 1/(60+순위)로 더한다. 순위만 보므로 잘 안 맞는 검색문(영어 문서에 대한 한국어 질문)의
             순위도 같은 무게로 섞인다.
    - "interleave"(기본): 위 두 순위에서 번갈아 하나씩 고른다.
    keywords 가 있으면 어휘 검색 순위(_lexical)를 세 번째 순위로 함께 번갈아 고른다(하이브리드 검색).
    MMR 이면 합친 후보 상위 fetch_k 건에서 다양성을 고려해 top_k 건을 고른다."""
    cfg = settings()["retrieval"]
    k = top_k or cfg["top_k"]
    mmr = (search_type or cfg["search_type"]) == "mmr"
    n = max(cfg["mmr_fetch_k"], k) if mmr else k
    queries = [q for q in dict.fromkeys(q.strip() for q in queries if q) if q] or [""]
    vectors = llm.embeddings().embed_documents(queries) if len(queries) > 1 else [llm.embeddings().embed_query(queries[0])]
    pool: dict[str, dict] = {}
    rrf: dict[str, float] = {}
    for vector in vectors:
        for rank, c in enumerate(_candidates(item_id, vector, n, scopes)):
            if c["id"] not in pool or c["distance"] < pool[c["id"]]["distance"]:
                pool[c["id"]] = c
            rrf[c["id"]] = rrf.get(c["id"], 0.0) + 1 / (RRF_K + rank + 1)
    by_rrf = sorted(pool.values(), key=lambda c: -rrf[c["id"]])
    by_min = sorted(pool.values(), key=lambda c: c["distance"])
    by_lex = _lexical(scopes[0] if scopes else item_id, keywords or [], vectors, n)
    mode = fusion or cfg.get("fusion", "interleave")
    if mode == "rrf":
        lists = [by_rrf, by_lex]
    elif mode == "min":
        lists = [by_min, by_lex]
    else:  # interleave: 정확히 맞는 청크(min) · 두 검색문이 함께 찾은 청크(rrf) · 이름이 그대로 든 청크(어휘)를 고루
        lists = [by_min, by_rrf, by_lex]
    lists = [l for l in lists if l]
    ranked, seen = [], set()
    for i in range(max((len(l) for l in lists), default=0)):
        for l in lists:
            if i < len(l) and l[i]["id"] not in seen:
                seen.add(l[i]["id"])
                ranked.append(l[i])
    chosen = _mmr(ranked[:n], k, cfg["mmr_lambda"]) if mmr else ranked[:k]
    return [{"id": c["id"], "content": c["content"], "metadata": c["metadata"]} for c in chosen]


def search_docs(item_id: str, query: str, top_k: int | None = None, search_type: str | None = None) -> list[dict]:
    """검색문 하나로 외부 문서 청크 검색 (앨범 + 인물 범위)."""
    return search_docs_multi(item_id, [query], top_k, search_type)


def retrieve(item_id: str, query: str, top_k: int | None = None, search_type: str | None = None,
             extra_queries: list[str] | None = None, keywords: list[str] | None = None) -> list[Evidence]:
    meta = store.get_by_ids("meta", [item_id])
    docs = search_docs_multi(item_id, [query, *(extra_queries or [])], top_k, search_type, keywords=keywords)
    return build_evidence(meta + docs)


def retrieve_compare(item_id: str, other_id: str, query: str, top_k: int | None = None, search_type: str | None = None,
                     extra_queries: list[str] | None = None, keywords: list[str] | None = None) -> list[Evidence]:
    """두 앨범 비교: 두 메타데이터 청크(항상 근거 1 · 2번) + 앨범마다 따로 검색한 문서를 번갈아 합친다.
    한쪽 앨범 문서만 근거를 차지하지 않도록 앨범별로 같은 몫(top_k 의 3/4씩)을 준다."""
    k = top_k or settings()["retrieval"]["top_k"]
    each = max(3, round(k * 0.75))
    meta = store.get_by_ids("meta", [item_id]) + store.get_by_ids("meta", [other_id])
    queries = [query, *(extra_queries or [])]
    a = search_docs_multi(item_id, queries, each, search_type, keywords=keywords)
    b = search_docs_multi(other_id, queries, each, search_type, keywords=keywords)
    mixed = [d for pair in zip(a, b) for d in pair] + a[len(b):] + b[len(a):]
    return build_evidence(meta + mixed)


def retrieve_person(person_id: str, query: str, top_k: int | None = None, search_type: str | None = None,
                    extra_queries: list[str] | None = None, keywords: list[str] | None = None) -> list[Evidence]:
    """아티스트 · 프로듀서에 대한 질문: 그 인물의 위키 문서(E:<QID>)를 주 범위로, 참여한 앨범들의 문서를 보조 범위로 검색한다.
    대표 앨범(인지도 상위 3장)의 메타데이터 청크를 앞에 둔다."""
    p = domain.people_index().get(person_id.removeprefix(domain.ENTITY_PREFIX))
    if not p:
        return []
    by_id = domain.items_by_id()
    albums = sorted(p["as_artist"] + p["as_producer"], key=lambda i: -by_id[i].get("sitelinks", 0))
    scopes = [f"{domain.ENTITY_PREFIX}{p['id']}", *albums[:40]]
    meta = store.get_by_ids("meta", albums[:3])
    docs = search_docs_multi(scopes[0], [query, *(extra_queries or [])], top_k, search_type, keywords=keywords, scopes=scopes)
    return build_evidence(meta + docs)


def retrieve_sample(key: str, query: str, top_k: int | None = None, search_type: str | None = None,
                    extra_queries: list[str] | None = None, keywords: list[str] | None = None) -> list[Evidence]:
    """샘플 원곡 질문.
    ① 원곡 문서(위키, "S:<키>" 범위) — 힙합에서 어떻게 쓰였는지가 가장 잘 나온다. 앞에 최대 4청크.
    ② 그 원곡을 쓴 곡이 실린 앨범들(최대 8장, 시대가 고루 섞이게) — 원곡 제목 · 아티스트와 그 앨범에서 원곡을 쓴 곡 제목을
       어휘 검색어로 넣어 수록곡 크레딧 · 곡 문서(Composition 섹션) 청크를 우선 찾는다."""
    from crate.service import samples

    key = key.removeprefix(domain.SAMPLE_PREFIX)
    o = samples.original(key)
    if not o:
        return []
    albums = list(dict.fromkeys(u["item_id"] for u in o["uses"]))
    step = max(1, len(albums) // 8)
    albums = albums[::step][:8]
    names = list(dict.fromkeys([o["title"], o["artist"], *(keywords or [])]))
    k = top_k or settings()["retrieval"]["top_k"]
    each = max(2, round(k * 1.5 / len(albums)))
    queries = [query, *(extra_queries or [])]
    scope = f"{domain.SAMPLE_PREFIX}{key}"
    original_docs = search_docs_multi(scope, queries, 4, search_type, keywords=[o["title"]], scopes=[scope])
    tracks_of = {}
    for u in o["uses"]:
        tracks_of.setdefault(u["item_id"], []).append(u["track"])
    per_album = [search_docs_multi(a, queries, each, search_type, keywords=names + tracks_of.get(a, []), scopes=[a])
                 for a in albums]
    mixed = [d for group in zip(*per_album) for d in group] if per_album else []
    seen = {d["id"] for d in mixed}
    mixed += [d for group in per_album for d in group if d["id"] not in seen]
    return build_evidence(original_docs + mixed[: max(k, 12)])


def search_items(condition: str, k: int | None = None) -> list[dict]:
    """조건 기반 탐색(F2011)의 1차 후보: 메타데이터 컬렉션에서 조건과 유사한 항목."""
    k = k or settings()["retrieval"]["explore_candidates"]
    docs = store.store("meta").similarity_search(condition, k=k)
    return [d.metadata for d in docs]
