"""아티스트 · 프로듀서 페이지 (도메인 특화 기능).

앨범 메타데이터의 아티스트 · 프로듀서(Wikidata QID)로 사람을 묶어,
디스코그래피 타임라인 · 프로듀서 참여작 · 자주 함께한 사람 · 인물 위키 문서를 보여준다.
질문은 rag_service.ask(mode="person") 가 받는다(그 인물의 위키 문서 + 참여 앨범 문서를 근거로).
"""
from collections import Counter

from crate.collect import pipeline
from crate.data_prep import domain


def _albums_of(p: dict) -> list[dict]:
    by_id = domain.items_by_id()
    return [by_id[i] for i in p["as_artist"] + p["as_producer"]]


def people(q: str = "", limit: int = 60) -> list[dict]:
    """인물 목록 (참여 앨범 수 순). q 가 있으면 이름(영 · 한)으로 거른다."""
    key = q.strip().lower()
    log = pipeline.collect_log().data
    rows = []
    for p in domain.people_index().values():
        if key and key not in f"{p['name']} {p['name_ko'] or ''}".lower():
            continue
        rows.append({
            "id": p["id"], "name": p["name"], "name_ko": p["name_ko"],
            "albums": len(p["as_artist"]), "produced": len(p["as_producer"]),
            "has_docs": bool(log.get(f"{domain.ENTITY_PREFIX}{p['id']}", {}).get("docs")),
            "cover_item": (p["as_artist"] or p["as_producer"])[0],
        })
    rows.sort(key=lambda r: (-(r["albums"] * 2 + r["produced"]), r["name"].lower()))
    return rows[:limit]


def profile(person_id: str) -> dict | None:
    """인물 1명: 앨범(아티스트 · 프로듀서) · 활동 연도 · 자주 함께한 사람 · 스타일 분포 · 인물 위키 문서."""
    p = domain.people_index().get(person_id)
    if not p:
        return None
    index = domain.people_index()
    by_id = domain.items_by_id()
    own = [by_id[i] for i in p["as_artist"]]
    produced = [by_id[i] for i in p["as_producer"]]
    years = [it["year"] for it in own + produced if it.get("year")]

    # 자주 함께한 사람: 내 앨범의 프로듀서 + 내가 프로듀싱한 앨범의 아티스트 (본인 제외)
    together = Counter()
    for it in own:
        together.update(q for q in dict.fromkeys(it.get("producer_ids") or []) if q != person_id)
    for it in produced:
        together.update(q for q in dict.fromkeys(it.get("artist_ids") or []) if q != person_id)
    tags = Counter(t for it in own + produced for t in domain.item_tags(it))
    labels = {k: label for k, label, *_ in domain.STYLE_TAGS}

    docs = pipeline.collect_log().data.get(f"{domain.ENTITY_PREFIX}{person_id}", {}).get("docs", {})
    return {
        "id": person_id, "name": p["name"], "name_ko": p["name_ko"],
        "as_artist": [it["id"] for it in own], "as_producer": [it["id"] for it in produced],
        "years": [min(years), max(years)] if years else None,
        "collaborators": [{"id": q, "name": index[q]["name"], "count": n} for q, n in together.most_common(12) if q in index],
        "tags": [{"key": k, "label": labels.get(k, k), "count": n} for k, n in tags.most_common(6)],
        "documents": [{"title": d["title"], "url": d.get("url", ""), "lang": d.get("lang", ""), "chunks": d.get("chunks", 0)}
                      for d in docs.values()],
        "suggestions": [
            f"{p['name']}의 커리어는 어떻게 변해 왔어?",
            f"{p['name']}의 대표작과 그 평가는?",
            f"{p['name']}와 가장 자주 함께한 사람은 누구고 어떤 작업을 했어?",
        ],
    }


def pseudo_item(person_id: str) -> dict | None:
    """프롬프트 1(검색문 · 어휘 검색어)에 넘길 '항목' 모양의 인물 요약."""
    prof = profile(person_id)
    if not prof:
        return None
    albums = _albums_of(domain.people_index()[person_id])
    return {
        "id": f"{domain.ENTITY_PREFIX}{person_id}", "title": prof["name"], "artists": [prof["name"]],
        "artists_ko": [prof["name_ko"]] if prof["name_ko"] else [],
        "release_date": f"{prof['years'][0]}–{prof['years'][1]}" if prof["years"] else "미상",
        "genres": [t["label"] for t in prof["tags"]],
        "producers": [c["name"] for c in prof["collaborators"][:8]],
        "_albums": [a["title"] for a in albums[:12]],
    }
