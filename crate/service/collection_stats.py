"""컬렉션 현황 통계 (웹 · Streamlit 공통). 수집 기록 · 캐시를 디스크에서 새로 읽는다(다른 프로세스가 수집 중일 수 있음)."""
import json
from collections import Counter

from crate.core import jobs
from crate.core.config import path, settings
from crate.core import llm
from crate.data_prep import domain


def _collect_log() -> dict:
    p = path("chroma_dir") / "collect_log.json"
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    except (OSError, ValueError):
        return {}


def _previews() -> tuple[int, int, int]:
    """(확인한 앨범, 미리듣기 있는 앨범, 곡 수)"""
    d = path("cache_dir") / "previews"
    checked = available = tracks = 0
    for p in d.glob("Q*.json") if d.exists() else []:
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        checked += 1
        available += bool(data.get("available"))
        tracks += len(data.get("tracks", []))
    return checked, available, tracks


def source_key(d: dict, scope: str = "") -> str:
    if scope.startswith(domain.ENTITY_PREFIX):
        return "아티스트 · 프로듀서 문서 (위키)"
    if scope.startswith(domain.SAMPLE_PREFIX):
        return "샘플 원곡 문서 (위키)"
    if str(d.get("query", "")).startswith("수록곡 문서:"):
        return "힙합 곡 문서 (위키)"
    if d.get("source_type") == "musicbrainz":
        return "MusicBrainz 수록곡"
    if not d.get("own"):
        return "질문 중 추가 수집 (위키)"
    return "위키백과 (한국어)" if d.get("lang") == "ko" else "위키백과 (영어)"


def collection_stats(recent: int = 30) -> dict:
    from crate.vectorstore import store

    items = domain.load_items()
    by_id = {it["id"]: it for it in items}
    log = _collect_log()
    docs = [(iid, did, d) for iid, v in log.items() for did, d in v.get("docs", {}).items()]

    sources_docs, sources_chunks = Counter(), Counter()
    for scope, _, d in docs:
        sources_docs[source_key(d, scope)] += 1
        sources_chunks[source_key(d, scope)] += d.get("chunks", 0)
    entities = sum(1 for k, v in log.items() if k.startswith(domain.ENTITY_PREFIX) and any(v.get("own", {}).values()))

    # 앨범마다 '있을 수 있는' 자체 문서(위키 언어판 + MusicBrainz)를 모두 시도했으면 완료로 본다.
    # 한국어 위키가 없는 앨범이 많아 '3종'을 기준으로 삼으면 실제로 끝난 앨범도 미완료로 보인다.
    own_full = own_part = 0
    for it in items:
        expected = set(domain.item_wiki_titles(it)) | ({"musicbrainz"} if domain.item_release_group(it) else set())
        tried = set(log.get(it["id"], {}).get("own", {}))
        own_full += expected <= tried
        own_part += bool(tried) and not expected <= tried

    checked, with_preview, tracks = _previews()
    covers_p = domain.covers_path()
    covers = json.loads(covers_p.read_text(encoding="utf-8")) if covers_p.exists() else {}
    decades = Counter(f"{it['year'] // 10 * 10}년대" for it in items if it.get("year"))
    genres = Counter(g for it in items for g in (it.get("genres_ko") or it.get("genres") or [])[:6])

    s = settings()
    return {
        "totals": {
            "albums": len(items),
            "meta_indexed": store.count("meta"),
            "documents": len(docs),
            "doc_chunks": store.count("docs"),
            "albums_full_docs": own_full,
            "albums_partial_docs": own_part,
            "previews_checked": checked,
            "previews_available": with_preview,
            "preview_tracks": tracks,
            "covers_available": sum(1 for v in covers.values() if v),
            "entities": entities,
        },
        "sources": [{"source": k, "documents": sources_docs[k], "chunks": sources_chunks[k]}
                    for k in sorted(sources_docs, key=lambda k: -sources_chunks[k])],
        "decades": [{"label": k, "value": v} for k, v in sorted(decades.items())],
        "genres": [{"label": k, "value": v} for k, v in genres.most_common(10)],
        "recent_documents": [
            {"album": by_id.get(iid, {}).get("title", iid), "item_id": iid, "title": d["title"], "source": source_key(d, iid),
             "chunks": d.get("chunks", 0), "query": d.get("query", ""), "url": d.get("url", ""), "indexed_at": d.get("indexed_at", "")}
            for iid, _, d in sorted(docs, key=lambda x: x[2].get("indexed_at", ""), reverse=True)[:recent]
        ],
        "jobs": jobs.read_jobs(),
        "settings": {
            "embedding_model": s["llm"]["embedding_model"],
            "answer_model": llm.model_name("answer"),
            "query_model": llm.model_name("query"),
            "chunk_size": s["chunking"]["chunk_size"],
            "chunk_overlap": s["chunking"]["chunk_overlap"],
            "top_k": s["retrieval"]["top_k"],
            "search_type": s["retrieval"]["search_type"],
            "mmr_fetch_k": s["retrieval"]["mmr_fetch_k"],
            "mmr_lambda": s["retrieval"]["mmr_lambda"],
            "fusion": s["retrieval"].get("fusion", "interleave"),
            "entity_penalty": s["retrieval"].get("entity_penalty", 0.0),
        },
        "sources_markdown": (path("items").parent / "SOURCES.md").read_text(encoding="utf-8"),
    }
