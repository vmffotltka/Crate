"""외국 힙합 앨범 메타데이터 수집 (F2001 데이터 준비, 도메인 전용).

1) Wikidata SPARQL : 힙합(및 하위 장르) 앨범 중 영어 위키백과 문서가 있는 항목을
                     sitelink 수(언어판 개수 = 인지도 지표) 순으로 조회한다.
2) Wikidata API    : 아티스트 · 발매일 · 장르 · 레이블 · 프로듀서 · 수상 등 속성과
                     ko/en 라벨을 조회하고, 한국 아티스트 앨범은 제외한다.
3) Wikipedia API   : 문서 도입부 요약(ko, en)을 붙인다.

출처와 이용 조건(NF2007): Wikidata 는 CC0, Wikipedia 요약은 CC BY-SA 4.0 (data/SOURCES.md).

실행: python -m crate.data_prep.collect_albums [--limit 300] [--min-sitelinks 5]
"""
import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

from crate.core.http import PoliteSession

ROOT = Path(__file__).resolve().parents[2]  # 프로젝트 루트
OUT_PATH = ROOT / "data" / "albums.json"

SPARQL_URL = "https://query.wikidata.org/sparql"
WIKIDATA_API = "https://www.wikidata.org/w/api.php"
WIKIPEDIA_API = "https://{lang}.wikipedia.org/w/api.php"

HIP_HOP = "Q11401"
# 힙합 하위 장르 중 록 · 메탈 계열(rap rock, nu metal 등)은 핵심 장르에서 뺀다.
# 이 장르만 달린 앨범(Linkin Park 등)은 '외국 힙합' 범위 밖으로 본다.
NON_CORE_PARENTS = ("Q11399", "Q38848")  # rock music, heavy metal music
SOUTH_KOREA = "Q884"
HUMAN = "Q5"
RAPPER = "Q2252262"
VARIOUS_ARTISTS = "Q3108914"
ALBUM_TYPES = {
    "Q482994": "album",
    "Q208569": "studio album",
    "Q1892995": "mixtape",
    "Q169930": "EP",
}

P_INSTANCE_OF = "P31"
P_PERFORMER = "P175"
P_GENRE = "P136"
P_LABEL = "P264"
P_PRODUCER = "P162"
P_PUBDATE = "P577"
P_AWARD = "P166"
P_COUNTRY_ORIGIN = "P495"
P_CITIZENSHIP = "P27"
P_OCCUPATION = "P106"
P_MB_RELEASE_GROUP = "P436"

CORE_GENRE_QUERY = """
SELECT DISTINCT ?genre WHERE {
  ?genre wdt:P279* wd:%(hiphop)s .
  FILTER NOT EXISTS { VALUES ?parent { %(parents)s } ?genre wdt:P279* ?parent . }
}
"""

ALBUM_QUERY = """
SELECT DISTINCT ?album ?sitelinks ?enTitle ?koTitle WHERE {
  VALUES ?type { %(types)s }
  VALUES ?genre { %(genres)s }
  ?album wdt:P31 ?type ;
         wdt:P136 ?genre ;
         wikibase:sitelinks ?sitelinks .
  ?en schema:about ?album ; schema:isPartOf <https://en.wikipedia.org/> ; schema:name ?enTitle .
  OPTIONAL { ?ko schema:about ?album ; schema:isPartOf <https://ko.wikipedia.org/> ; schema:name ?koTitle . }
  FILTER(?sitelinks >= %(min_sitelinks)d)
}
ORDER BY DESC(?sitelinks)
LIMIT %(limit)d
"""


def log(msg: str) -> None:
    print(msg, flush=True)


def chunks(seq: list, size: int):
    for i in range(0, len(seq), size):
        yield seq[i : i + size]


# ---------------------------------------------------------------- 1) SPARQL
def query_core_genres(http: PoliteSession) -> set[str]:
    query = CORE_GENRE_QUERY % {
        "hiphop": HIP_HOP,
        "parents": " ".join(f"wd:{q}" for q in NON_CORE_PARENTS),
    }
    data = http.post_json(SPARQL_URL, {"query": query, "format": "json"})
    return {b["genre"]["value"].rsplit("/", 1)[-1] for b in data["results"]["bindings"]}


def query_candidates(http: PoliteSession, core_genres: set[str], limit: int, min_sitelinks: int) -> list[dict]:
    query = ALBUM_QUERY % {
        "types": " ".join(f"wd:{q}" for q in ALBUM_TYPES),
        "genres": " ".join(f"wd:{q}" for q in sorted(core_genres)),
        "min_sitelinks": min_sitelinks,
        "limit": limit,
    }
    data = http.post_json(SPARQL_URL, {"query": query, "format": "json"})
    seen, rows = set(), []
    for b in data["results"]["bindings"]:
        qid = b["album"]["value"].rsplit("/", 1)[-1]
        if qid in seen:
            continue
        seen.add(qid)
        rows.append({
            "id": qid,
            "sitelinks": int(b["sitelinks"]["value"]),
            "en_title": b["enTitle"]["value"],
            "ko_title": b.get("koTitle", {}).get("value"),
        })
    return rows


# ------------------------------------------------------------ 2) Wikidata API
def fetch_entities(http: PoliteSession, ids: list[str], props: str) -> dict[str, dict]:
    """wbgetentities 로 최대 50개씩 조회. maxlag 응답이면 잠시 쉬고 다시 시도한다."""
    out: dict[str, dict] = {}
    for batch in chunks(sorted(set(ids)), 50):
        params = {
            "action": "wbgetentities", "ids": "|".join(batch), "props": props,
            "languages": "ko|en|mul", "format": "json", "maxlag": 5,
        }
        for attempt in range(5):
            data = http.get_json(WIKIDATA_API, params)
            if data.get("error", {}).get("code") == "maxlag":
                time.sleep(5 * (attempt + 1))
                continue
            break
        out.update(data.get("entities", {}))
    return out


def claim_ids(entity: dict, prop: str) -> list[str]:
    ids = []
    for c in entity.get("claims", {}).get(prop, []):
        if c.get("rank") == "deprecated":
            continue
        val = c.get("mainsnak", {}).get("datavalue", {}).get("value")
        if isinstance(val, dict) and "id" in val and val["id"] not in ids:
            ids.append(val["id"])
    return ids


def claim_strings(entity: dict, prop: str) -> list[str]:
    vals = []
    for c in entity.get("claims", {}).get(prop, []):
        val = c.get("mainsnak", {}).get("datavalue", {}).get("value")
        if isinstance(val, str):
            vals.append(val)
    return vals


def earliest_date(entity: dict) -> str | None:
    """P577 중 가장 이른 날짜. 정밀도(일/월/년)에 맞춰 잘라 돌려준다."""
    best = None
    for c in entity.get("claims", {}).get(P_PUBDATE, []):
        val = c.get("mainsnak", {}).get("datavalue", {}).get("value")
        if not isinstance(val, dict) or "time" not in val:
            continue
        t = val["time"].lstrip("+")[:10]  # YYYY-MM-DD
        precision = val.get("precision", 11)
        t = t[:4] if precision <= 9 else t[:7] if precision == 10 else t
        if best is None or t < best:
            best = t
    return best


DISAMBIG_RE = re.compile(r"\s*\([^()]*(?:album|EP|mixtape|음반|앨범|믹스테이프)[^()]*\)$", re.I)


def strip_disambiguation(title: str | None) -> str | None:
    """위키 문서 제목의 구분 괄호 제거. 예) 'Trench (album)' → 'Trench', 'Dangerous (마이클 잭슨의 음반)' → 'Dangerous'"""
    return DISAMBIG_RE.sub("", title).strip() if title else title


def label(entity: dict | None, lang: str) -> str | None:
    """ko/en 라벨. 인물 라벨은 'mul'(다국어 공통)에만 있는 경우가 많아 en 은 mul 로 보완한다."""
    if not entity:
        return None
    labels = entity.get("labels", {})
    for code in (lang, "mul") if lang == "en" else (lang,):
        if code in labels:
            return labels[code]["value"]
    return None


# ----------------------------------------------------------- 3) Wikipedia API
def fetch_extracts(http: PoliteSession, lang: str, titles: list[str], max_chars: int) -> dict[str, str]:
    """문서 도입부 평문 요약. 리다이렉트/정규화된 제목은 원래 제목으로 되돌려 매핑한다."""
    out: dict[str, str] = {}
    for batch in chunks(titles, 20):  # exintro 사용 시 exlimit 최대 20
        data = http.get_json(WIKIPEDIA_API.format(lang=lang), {
            "action": "query", "prop": "extracts", "exintro": 1, "explaintext": 1,
            "exlimit": 20, "redirects": 1, "titles": "|".join(batch),
            "format": "json", "formatversion": 2, "maxlag": 5,
        })
        q = data.get("query", {})
        back = {}
        for m in q.get("normalized", []) + q.get("redirects", []):
            back[m["to"]] = back.get(m["from"], m["from"])
        for page in q.get("pages", []):
            text = (page.get("extract") or "").strip()
            if text:
                out[back.get(page["title"], page["title"])] = text[:max_chars]
    return out


def wiki_url(lang: str, title: str | None) -> str | None:
    return f"https://{lang}.wikipedia.org/wiki/{title.replace(' ', '_')}" if title else None


# -------------------------------------------------------------------- main
def is_korean(album: dict, performers: list[dict]) -> bool:
    if SOUTH_KOREA in claim_ids(album, P_COUNTRY_ORIGIN):
        return True
    return any(
        SOUTH_KOREA in claim_ids(p, P_CITIZENSHIP) + claim_ids(p, P_COUNTRY_ORIGIN)
        for p in performers
    )


def is_hiphop_act(performer: dict, core_genres: set[str]) -> bool:
    """개인은 직업이 래퍼, 그룹은 그룹 장르에 핵심 힙합 장르가 있어야 힙합 아티스트로 본다."""
    if HUMAN in claim_ids(performer, P_INSTANCE_OF):
        return RAPPER in claim_ids(performer, P_OCCUPATION)
    return bool(core_genres & set(claim_ids(performer, P_GENRE)))


def build_records(http: PoliteSession, candidates: list[dict], core_genres: set[str],
                  target: int, max_chars: int) -> tuple[list[dict], dict]:
    log(f"[2/3] 앨범 속성 조회: {len(candidates)}건")
    albums = fetch_entities(http, [c["id"] for c in candidates], "claims|labels")

    ref_props = (P_PERFORMER, P_GENRE, P_LABEL, P_PRODUCER, P_AWARD, P_INSTANCE_OF)
    ref_ids = {i for a in albums.values() for p in ref_props for i in claim_ids(a, p)}
    log(f"      참조 항목(아티스트·장르·레이블 등) 라벨 조회: {len(ref_ids)}건")
    refs = fetch_entities(http, list(ref_ids), "labels|claims")

    def names(ids: list[str], lang: str = "en") -> list[str]:
        result = []
        for i in ids:
            name = label(refs.get(i), lang) or (label(refs.get(i), "en") if lang != "en" else None)
            if name and name not in result:
                result.append(name)
        return result

    stats = {"no_entity": 0, "korean": 0, "no_performer": 0, "not_hiphop_act": 0}
    records = []
    for c in candidates:
        album = albums.get(c["id"])
        if not album or "missing" in album:
            stats["no_entity"] += 1
            continue
        performer_ids = [i for i in claim_ids(album, P_PERFORMER) if i != VARIOUS_ARTISTS]
        if not performer_ids:
            stats["no_performer"] += 1
            continue
        performers = [refs.get(i, {}) for i in performer_ids]
        if is_korean(album, performers):
            stats["korean"] += 1
            continue
        if not any(is_hiphop_act(p, core_genres) for p in performers):
            stats["not_hiphop_act"] += 1
            continue
        date = earliest_date(album)
        types = [ALBUM_TYPES[t] for t in claim_ids(album, P_INSTANCE_OF) if t in ALBUM_TYPES]
        records.append({
            "id": c["id"],
            "title": strip_disambiguation(label(album, "en") or c["en_title"]),
            "title_ko": strip_disambiguation(label(album, "ko") or c["ko_title"]),
            "artists": names(performer_ids),
            "artists_ko": names(performer_ids, "ko"),
            "artist_ids": performer_ids,                       # 아티스트 문서(엔티티 문서) 연결용
            "producer_ids": claim_ids(album, P_PRODUCER),
            "release_date": date,
            "year": int(date[:4]) if date else None,
            "album_type": "studio album" if "studio album" in types else (types[0] if types else "album"),
            "genres": names(claim_ids(album, P_GENRE)),
            "genres_ko": names(claim_ids(album, P_GENRE), "ko"),
            "labels": names(claim_ids(album, P_LABEL)),
            "producers": names(claim_ids(album, P_PRODUCER)),
            "awards": names(claim_ids(album, P_AWARD)),
            "summary_ko": None,
            "summary_en": None,
            "wiki": {"ko": c["ko_title"], "en": c["en_title"]},
            "urls": {
                "wikidata": f"https://www.wikidata.org/wiki/{c['id']}",
                "wiki_ko": wiki_url("ko", c["ko_title"]),
                "wiki_en": wiki_url("en", c["en_title"]),
            },
            "musicbrainz_release_group": (claim_strings(album, P_MB_RELEASE_GROUP) or [None])[0],
            "sitelinks": c["sitelinks"],
        })
        if len(records) >= target:
            break

    log(f"[3/3] 위키백과 도입부 요약 조회: {len(records)}건")
    en = fetch_extracts(http, "en", [r["wiki"]["en"] for r in records], max_chars)
    ko_titles = [r["wiki"]["ko"] for r in records if r["wiki"]["ko"]]
    ko = fetch_extracts(http, "ko", ko_titles, max_chars) if ko_titles else {}
    for r in records:
        r["summary_en"] = en.get(r["wiki"]["en"])
        r["summary_ko"] = ko.get(r["wiki"]["ko"]) if r["wiki"]["ko"] else None
    return records, stats


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    load_dotenv(ROOT / ".env")
    ap = argparse.ArgumentParser(description="외국 힙합 앨범 메타데이터 수집")
    ap.add_argument("--limit", type=int, default=300, help="저장할 앨범 수")
    ap.add_argument("--min-sitelinks", type=int, default=5, help="최소 위키 언어판 수(인지도 하한)")
    ap.add_argument("--summary-chars", type=int, default=1500, help="요약 최대 글자 수")
    args = ap.parse_args()

    http = PoliteSession(min_interval=0.5)
    log("[1/3] Wikidata SPARQL 로 힙합 앨범 후보 조회")
    core_genres = query_core_genres(http)
    log(f"      핵심 힙합 장르 {len(core_genres)}개")
    # 한국 아티스트 · 비힙합 아티스트 제외로 줄어드는 몫을 감안해 여유 있게 가져온다.
    candidates = query_candidates(http, core_genres, args.limit * 3, args.min_sitelinks)
    log(f"      후보 {len(candidates)}건")

    records, stats = build_records(http, candidates, core_genres, args.limit, args.summary_chars)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "domain": "foreign-hiphop-albums",
        "collected_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sources": {
            "metadata": "Wikidata (CC0 1.0)",
            "summary": "Wikipedia ko/en lead section (CC BY-SA 4.0)",
        },
        "count": len(records),
        "albums": records,
    }
    OUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    with_ko = sum(1 for r in records if r["wiki"]["ko"])
    log(f"\n저장: {OUT_PATH}  ({len(records)}건)")
    log(f"제외: 한국 아티스트 {stats['korean']} · 비힙합 아티스트 {stats['not_hiphop_act']} · "
        f"아티스트 없음 {stats['no_performer']} · 엔티티 없음 {stats['no_entity']}")
    log(f"아티스트 이름 누락: {sum(1 for r in records if not r['artists'])}")
    log(f"한국어 위키 문서 보유: {with_ko}/{len(records)}  ·  영어 요약 보유: {sum(1 for r in records if r['summary_en'])}")
    for field in ("year", "producers", "labels", "awards"):
        log(f"  {field:<10} 채움 {sum(1 for r in records if r[field])}/{len(records)}")


if __name__ == "__main__":
    main()
