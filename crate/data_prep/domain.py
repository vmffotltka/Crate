"""외국 힙합 도메인 정의. 도메인에 묶인 부분은 여기(데이터 준비 영역)에만 둔다 (NF2005).

다른 모듈(색인 · 검색 · 생성 · UI)은 이 파일의 함수와 상수만 쓰고, 앨범 필드 이름을 직접 알지 않는다.
도메인을 바꾸려면 이 파일과 collect_albums.py 만 교체하면 된다.
"""
import json
import re
from functools import lru_cache

from crate.core.config import path

ITEM_NOUN = "앨범"
META_SOURCE_LABEL = "앨범 메타데이터"   # 근거 출처 유형 표시 (F2007)
DISCLAIMER = None                       # 판단이 위험한 도메인이 아니므로 면책 안내 없음 (F2012)

# 화면에 띄울 예시 질문. {title} 은 선택한 앨범 제목으로 바뀐다.
SUGGESTIONS = {
    "qa": [
        "이 앨범의 프로듀서들은 각각 어떤 역할을 했어?",
        "{title} 이라는 제목에는 어떤 의미가 있어?",
        "발매 당시 평가와 판매 성적은 어땠어?",
        "이 앨범이 이후 힙합에 남긴 영향은?",
    ],
    "guide": [
        "처음 듣는 사람을 위한 청취 가이드를 써 줘.",
        "프로덕션과 샘플 위주로 청취 가이드를 써 줘.",
        "가사와 스토리텔링에 집중한 청취 가이드를 써 줘.",
    ],
    "factcheck": [
        "{title} 은(는) 그래미 올해의 앨범을 수상했다.",
        "{title} 은(는) 발매 첫 주에 빌보드 200 1위로 데뷔했다.",
        "{title} 은(는) 아티스트의 데뷔 앨범이다.",
    ],
    "compare": [
        "프로듀싱과 샘플 사용을 중심으로 비교해 줘.",
        "가사 주제와 스토리텔링을 중심으로 비교해 줘.",
        "발매 당시 평가와 이후 영향을 중심으로 비교해 줘.",
    ],
}

EXPLORE_EXAMPLES = [
    "90년대 이스트코스트 붐뱁 앨범",
    "재즈 샘플을 적극적으로 쓴 앨범",
    "닥터 드레가 프로듀싱한 웨스트코스트 앨범",
    "2010년대에 나온 래퍼의 데뷔 앨범",
    "그래미 최우수 랩 앨범 수상작",
]


@lru_cache(maxsize=1)
def load_items() -> list[dict]:
    """data/albums.json 을 읽는다. 파일이 없으면 빈 목록."""
    p = path("items")
    if not p.exists():
        return []
    return json.loads(p.read_text(encoding="utf-8"))["albums"]


def items_by_id() -> dict[str, dict]:
    return {a["id"]: a for a in load_items()}


def display_name(item: dict) -> str:
    """선택 목록 · 근거 제목에 쓰는 이름. 예) Illmatic — Nas (1994)"""
    artists = ", ".join(item["artists"])
    return f"{item['title']} — {artists} ({item['year']})"


def _pair(en: list[str], ko: list[str]) -> str:
    """영문명 뒤에 한국어 이름이 다를 때만 괄호로 붙인다. 예) Nas (나스)"""
    out = []
    for i, name in enumerate(en):
        k = ko[i] if i < len(ko) else None
        out.append(f"{name} ({k})" if k and k != name else name)
    return ", ".join(out)


def item_text(item: dict) -> str:
    """앨범 1건 → 색인 텍스트 1개 (F2001).

    사용자가 앨범을 찾는 방식에 맞춰 속성을 고른다.
    - 이름: 영문 제목 · 한국어 제목 · 아티스트(영/한)  → "나스 일매틱" 같은 한국어 질의
    - 시기: 발매일 · 연대                               → "90년대 앨범"
    - 스타일: 장르(영/한)                               → "붐뱁", "웨스트코스트"
    - 제작: 레이블 · 프로듀서                           → "DJ 프리미어가 프로듀싱한"
    - 내용: 위키백과 도입부 요약(한/영)                  → "데뷔 앨범", "재즈 샘플" 같은 서술형 조건
    """
    decade = f"{item['year'] // 10 * 10}년대" if item.get("year") else ""
    lines = [
        f"앨범: {item['title']}" + (f" ({item['title_ko']})" if item.get("title_ko") and item["title_ko"] != item["title"] else ""),
        f"아티스트: {_pair(item['artists'], item.get('artists_ko', []))}",
        f"발매: {item.get('release_date') or '미상'} ({decade})",
        f"유형: {item.get('album_type', 'album')}",
        f"장르: {_pair(item.get('genres', []), item.get('genres_ko', []))}",
        f"레이블: {', '.join(item.get('labels', []))}",
        f"프로듀서: {', '.join(item.get('producers', []))}",
    ]
    if item.get("awards"):
        lines.append(f"수상: {', '.join(item['awards'])}")
    if item.get("summary_ko"):
        lines.append(f"소개: {item['summary_ko']}")
    if item.get("summary_en"):
        lines.append(f"Summary: {item['summary_en']}")
    return "\n".join(line for line in lines if not line.endswith(": "))


def item_brief(item: dict) -> str:
    """프롬프트 1 · 2 에 보여줄 짧은 항목 정보(요약 제외)."""
    return "\n".join([
        f"제목: {item['title']}",
        f"아티스트: {', '.join(item['artists'])}",
        f"발매: {item.get('release_date') or '미상'}",
        f"장르: {', '.join(item.get('genres', [])[:6])}",
        f"프로듀서: {', '.join(item.get('producers', [])[:8])}",
    ])


def item_summaries(item: dict) -> str:
    return " ".join(s for s in (item.get("summary_en"), item.get("summary_ko")) if s)


def matching_sentences(item: dict, keywords: list[str], limit: int = 3, extra_text: str = "") -> list[str]:
    """소개문(한 · 영)과 extra_text(앨범 자체 문서 중 키워드가 든 청크)에서 키워드가 들어 있는 문장.
    조건 탐색 검증에 '앞부분' 대신 '관련 문장'을 보여주기 위함. 문장은 300자까지만."""
    text = f"{item_summaries(item)} {extra_text}".replace("\n", " ")
    keys = [k.lower() for k in keywords if k.strip()]
    out: list[str] = []
    for s in re.split(r"(?<=[.!?。다])\s+", text):
        s = s.strip()[:300]
        if any(k in s.lower() for k in keys) and s not in out:
            out.append(s)
    return out[:limit]


def explore_line(item: dict, keywords: list[str] | None = None, summary_chars: int = 220, extra_text: str = "") -> str:
    """조건 탐색 선별 프롬프트에 넣을 후보 1줄 요약. 키워드가 있으면 그 키워드가 든 문장을 소개 대신 보여준다."""
    focus = matching_sentences(item, keywords or [], extra_text=extra_text)
    summary = " / ".join(focus) if focus else (item.get("summary_ko") or item.get("summary_en") or "").replace("\n", " ")[:summary_chars]
    awards = f" | 수상: {', '.join(item['awards'][:4])}" if item.get("awards") else ""
    return (
        f"- ID {item['id']} | {item['title']} — {', '.join(item['artists'])} | {item.get('year')} | "
        f"장르: {', '.join(item.get('genres', [])[:5])} | 레이블: {', '.join(item.get('labels', [])[:2])} | "
        f"프로듀서: {', '.join(item.get('producers', [])[:5])}{awards} | {'관련 문장' if focus else '소개'}: {summary}"
    )


def item_metadata(item: dict) -> dict:
    """메타데이터 청크에 함께 저장할 필드. Chroma 메타데이터는 스칼라만 받으므로 목록은 문자열로 잇는다."""
    return {
        "source_type": "meta",
        "item_id": item["id"],
        "title": display_name(item),
        "url": item["urls"].get("wiki_ko") or item["urls"]["wiki_en"],
        "year": item.get("year") or 0,
        "artists": ", ".join(item["artists"]),
        "genres": ", ".join(item.get("genres", [])),
    }


COVER_ATTRIBUTION = "커버 이미지: Cover Art Archive"


def cover_url(item: dict, size: int = 250) -> str | None:
    """Cover Art Archive 의 앨범 앞표지 (release group 기준, 크기 250 · 500 · 1200).
    주소만 만들고 이미지는 저장하지 않는다. 화면이 브라우저에서 직접 불러오고, 없으면 생성 슬리브로 대체한다."""
    rg = item.get("musicbrainz_release_group")
    return f"https://coverartarchive.org/release-group/{rg}/front-{size}" if rg else None


def covers_path():
    return path("cache_dir") / "covers.json"


def cover_available(item: dict) -> bool:
    """collect_covers 가 확인한 커버 유무. 아직 확인하지 않은 앨범은 False (깨진 이미지를 보이지 않도록)."""
    p = covers_path()
    if not p.exists():
        return False
    try:
        return bool(json.loads(p.read_text(encoding="utf-8")).get(item["id"]))
    except (OSError, ValueError):
        return False


ENTITY_PREFIX = "E:"
SAMPLE_PREFIX = "S:"   # 샘플 원곡 문서 범위 ("S:<원곡 키>")   # 아티스트 · 프로듀서 문서의 검색 범위 ID (앨범마다 중복 저장하지 않고 한 번만 색인)


def entity_scopes(item: dict) -> list[str]:
    """앨범 질문 때 함께 검색할 엔티티 문서 범위: 그 앨범의 아티스트 · 프로듀서."""
    ids = list(dict.fromkeys((item.get("artist_ids") or []) + (item.get("producer_ids") or [])))
    return [f"{ENTITY_PREFIX}{q}" for q in ids]


def search_scopes(item_id: str) -> list[str]:
    item = items_by_id().get(item_id)
    return [item_id, *(entity_scopes(item) if item else [])]


def item_release_group(item: dict) -> str | None:
    """MusicBrainz release group ID (수록곡 · 크레딧 출처, F2016)."""
    return item.get("musicbrainz_release_group")


def item_wiki_titles(item: dict) -> dict[str, str]:
    """항목 자체를 다룬 위키 문서 (F2003/F2004: 선별과 무관하게 항상 수집). {언어: 제목}"""
    return {lang: t for lang, t in item.get("wiki", {}).items() if t}


# ------------------------------------------------------------------ 크레이트 분류 (앨범 목록 필터)
# Wikidata 장르(영문)를 화면용 카테고리로 묶는다. 한 앨범이 여러 카테고리에 들 수 있다.
# 장르가 "hip-hop" 하나뿐인 앨범(약 절반)은 어느 카테고리에도 들지 않는다 — 원본 데이터의 한계.
STYLE_TAGS: list[tuple[str, str, str, set[str]]] = [
    # (키, 표시 이름, 묶음, Wikidata 장르)
    ("gangsta", "갱스터", "style", {"gangsta rap", "mafioso rap", "g-funk", "horrorcore"}),
    ("hardcore", "하드코어", "style", {"hardcore hip-hop", "horrorcore"}),
    ("alternative", "얼터너티브", "style", {"alternative hip-hop", "experimental hip-hop", "progressive rap",
                                         "underground hip-hop", "abstract hip-hop"}),
    ("pop", "팝 랩 · R&B", "style", {"pop rap", "contemporary r&b", "pop music", "hip house"}),
    ("trap", "트랩", "style", {"trap music", "trap", "drill", "mumble rap", "emo rap", "cloud rap"}),
    ("jazz", "재즈 · 컨셔스", "style", {"jazz rap", "conscious hip-hop", "political hip-hop"}),
    ("boombap", "붐뱁 · 올드스쿨", "style", {"boom bap", "golden age hip-hop", "old-school hip-hop"}),
    ("east", "동부", "region", {"east coast hip-hop"}),
    ("south", "남부", "region", {"southern hip-hop", "dirty south", "crunk", "bounce music", "chopped and screwed",
                                "memphis rap", "houston hip-hop", "atlanta hip-hop"}),
    ("west", "서부", "region", {"west coast hip-hop", "g-funk"}),
    ("midwest", "중서부", "region", {"midwest hip-hop", "chicago hip-hop", "detroit hip-hop"}),
    ("europe", "영국 · 유럽", "region", {"british hip-hop", "uk hip-hop", "grime", "german hip-hop", "french hip-hop", "uk drill"}),
]


def item_tags(item: dict) -> list[str]:
    genres = {g.lower() for g in item.get("genres", [])}
    return [key for key, _, _, members in STYLE_TAGS if genres & members]


def tag_catalog(items: list[dict]) -> list[dict]:
    """화면 필터 칩: [{key, label, group, count}] (묶음 안에서 앨범 수 순)."""
    counts = {key: 0 for key, *_ in STYLE_TAGS}
    for it in items:
        for key in item_tags(it):
            counts[key] += 1
    rows = [{"key": k, "label": label, "group": group, "count": counts[k]} for k, label, group, _ in STYLE_TAGS]
    return sorted(rows, key=lambda r: (r["group"] != "style", -r["count"]))


# ------------------------------------------------------------------ 인물 (아티스트 · 프로듀서)
@lru_cache(maxsize=1)
def people_index() -> dict[str, dict]:
    """앨범 메타데이터의 아티스트 · 프로듀서를 Wikidata QID 로 묶는다.
    {QID: {"id", "name", "name_ko", "as_artist": [앨범 ID], "as_producer": [앨범 ID]}} (앨범은 발매 연도 순)"""
    people: dict[str, dict] = {}
    items = load_items()
    for it in items:
        ko = it.get("artists_ko") or []
        for i, (qid, name) in enumerate(zip(it.get("artist_ids") or [], it["artists"])):
            p = people.setdefault(qid, {"id": qid, "name": name, "name_ko": None, "as_artist": [], "as_producer": []})
            if len(ko) == len(it["artists"]) and ko[i] and ko[i] != name:
                p["name_ko"] = p["name_ko"] or ko[i]
            p["as_artist"].append(it["id"])
        for qid, name in zip(it.get("producer_ids") or [], it.get("producers") or []):
            p = people.setdefault(qid, {"id": qid, "name": name, "name_ko": None, "as_artist": [], "as_producer": []})
            if it["id"] not in p["as_producer"]:
                p["as_producer"].append(it["id"])
    year = {it["id"]: it.get("year") or 9999 for it in items}
    for p in people.values():
        p["as_artist"].sort(key=lambda i: year[i])
        p["as_producer"] = sorted((i for i in p["as_producer"] if i not in p["as_artist"]), key=lambda i: year[i])
    return people
