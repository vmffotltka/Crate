"""'이 앨범이 좋았다면' 추천 (도메인 특화 기능).

이미 쌓아 둔 연결만으로 고른다 — LLM 을 쓰지 않아 즉시 나오고, 추천 이유가 모두 데이터에서 나온다.
  - 같은 프로듀서 (Wikidata 프로듀서, 3점 — 수십 장을 만든 프로듀서는 덜 특별하므로 참여작 10장 초과 2점 · 25장 초과 1.5점)
  - 같은 샘플 원곡 (MusicBrainz 샘플 관계, 원곡당 2점 · 최대 3곡)
  - 같은 스타일 · 지역 분류 (Wikidata 장르를 묶은 분류, 분류당 1점)
  - 같은 연대 (0.5점)
같은 아티스트의 앨범은 빼고(앨범 화면에 따로 있음), 한 아티스트당 한 장만 고른다. 동점이면 인지도 순.
"""
from crate.data_prep import domain
from crate.service import samples


def _producer_weight(p: dict) -> float:
    n = len(p["as_artist"]) + len(p["as_producer"])
    return 3.0 if n <= 10 else 2.0 if n <= 25 else 1.5


def recommend(item_id: str, k: int = 6) -> list[dict]:
    by_id = domain.items_by_id()
    me = by_id.get(item_id)
    if not me:
        return []
    people = domain.people_index()
    labels = {key: label for key, label, *_ in domain.STYLE_TAGS}
    my_artists = set(me.get("artist_ids") or []) | set(me["artists"])
    my_producers = {q for q in (me.get("producer_ids") or []) if q not in (me.get("artist_ids") or [])}
    my_tags = set(domain.item_tags(me))
    my_decade = me["year"] // 10 if me.get("year") else None

    idx = samples.index()
    my_originals = {original_key for original_key, uses in idx.users.items() if any(u["item_id"] == item_id for u in uses)}
    shared_originals: dict[str, list[str]] = {}
    for key in my_originals:
        for u in idx.users[key]:
            if u["item_id"] != item_id:
                shared_originals.setdefault(u["item_id"], [])
                if key not in shared_originals[u["item_id"]]:
                    shared_originals[u["item_id"]].append(key)

    scored = []
    for it in by_id.values():
        if it["id"] == item_id or my_artists & (set(it.get("artist_ids") or []) | set(it["artists"])):
            continue
        reasons, score = [], 0.0
        prods = [q for q in my_producers & set(it.get("producer_ids") or []) if q in people]
        if prods:
            score += sum(_producer_weight(people[q]) for q in prods)
            reasons.append({"kind": "producer", "text": f"같은 프로듀서 {', '.join(people[q]['name'] for q in prods[:2])}",
                            "source": "Wikidata"})
        origs = shared_originals.get(it["id"], [])
        if origs:
            score += 2 * min(len(origs), 3)
            names = [idx.names[o]["title"] for o in origs[:2]]
            reasons.append({"kind": "sample", "text": f"같은 원곡 샘플 · {', '.join(names)}" + (f" 외 {len(origs) - 2}곡" if len(origs) > 2 else ""),
                            "source": "MusicBrainz"})
        tags = my_tags & set(domain.item_tags(it))
        if tags:
            score += len(tags)
            reasons.append({"kind": "style", "text": " · ".join(labels[t] for t in sorted(tags, key=list(labels).index)[:3]),
                            "source": "Wikidata 장르"})
        if my_decade and it.get("year") and it["year"] // 10 == my_decade:
            score += 0.5
            if not prods and not origs:
                reasons.append({"kind": "era", "text": f"같은 {my_decade * 10}년대", "source": "Wikidata"})
        if score >= 2:   # 분류 · 연대만 겹치는 앨범은 너무 많으므로 기준을 둔다
            scored.append((score, it.get("sitelinks", 0), it, reasons))

    scored.sort(key=lambda x: (-x[0], -x[1]))
    picks, used_artists = [], set()
    for score, _, it, reasons in scored:
        artists = set(it.get("artist_ids") or it["artists"])
        if artists & used_artists:
            continue
        used_artists |= artists
        picks.append({"item_id": it["id"], "score": round(score, 1), "reasons": reasons[:2]})
        if len(picks) == k:
            break
    return picks
