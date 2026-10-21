"""수록곡 30초 미리듣기 (iTunes Search API). 음악 도메인 전용 기능이라 데이터 준비 영역에 둔다 (NF2005).

- 음원은 저장하지 않는다. Apple 이 제공하는 미리듣기 URL 만 화면에서 재생하고, 곡마다 Apple Music 링크를 붙인다.
- 곡 제목으로 바로 검색하면 트리뷰트 · 연주곡 앨범이 먼저 잡히므로, 앨범을 먼저 찾은 뒤 그 앨범의 수록곡을 가져온다.
- iTunes Search API 는 분당 약 20회 제한이 있어 호출 간격을 3초로 두고, 결과(찾지 못함 포함)를 앨범별로 캐시한다.
"""
import json
import re
import unicodedata
from datetime import datetime, timezone
from difflib import SequenceMatcher

from crate.core.config import path
from crate.core.http import PoliteSession

SEARCH = "https://itunes.apple.com/search"
LOOKUP = "https://itunes.apple.com/lookup"
COUNTRY = "US"
ATTRIBUTION = "미리듣기 제공: Apple Music"
MIN_SCORE = 0.7
MIN_TITLE = 0.8   # 제목이 이만큼 닮지 않으면 다른 작품(속편 · 리믹스 앨범 등)으로 본다
MIN_ARTIST = 0.75 # 아티스트가 다르면 동명 앨범 · 커버 앨범이다 (제목만 검색할 때 특히)
BAD_WORDS = ("tribute", "instrumental", "karaoke", "renditions", "made famous", "cover", "lullaby", "piano",
             "8-bit", "string quartet", "remix", "chopped", "screwed", "a cappella")
EDITION_RE = re.compile(r"\s*[\(\[][^()\[\]]*(deluxe|edition|remaster|expanded|anniversary|explicit|clean|version|bonus)[^()\[\]]*[\)\]]", re.I)
EDITION_TAIL_RE = re.compile(r"\s*[-:]?\s*(the\s+)?(remaster(ed)?|deluxe( edition)?|expanded edition|anniversary edition|ep|single)\s*$", re.I)
ARTIST_ALIASES = {"kanye west": ["ye"], "tupac shakur": ["2pac"], "the notorious b i g": ["notorious b i g"], "mos def": ["yasiin bey"]}


def _norm(text: str) -> str:
    t = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()
    t = EDITION_TAIL_RE.sub("", EDITION_RE.sub("", t)).replace("&", "and")
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def score(item: dict, cand: dict) -> float:
    """앨범 후보 점수: 제목 유사도 0.6 + 아티스트 0.3 + 발매연도 0.1, 트리뷰트 · 연주곡 등은 감점."""
    name = cand.get("collectionName", "")
    title = SequenceMatcher(None, _norm(item["title"]), _norm(name)).ratio()
    names = [n for a in item["artists"] for n in [_norm(a), *ARTIST_ALIASES.get(_norm(a), [])]]
    artist = max((_artist_sim(n, _norm(cand.get("artistName", ""))) for n in names), default=0)
    year = 0.0
    if item.get("year") and cand.get("releaseDate"):
        year = max(0.0, 1 - abs(int(cand["releaseDate"][:4]) - item["year"]) / 3)
    s = 0.6 * title + 0.3 * artist + 0.1 * year
    original = item["title"].lower()
    if any(w in name.lower() and w not in original for w in BAD_WORDS) or title < MIN_TITLE or artist < MIN_ARTIST:
        s -= 0.5
    return round(s, 3)


def _artist_sim(ours: str, theirs: str) -> float:
    """공동 명의('2Pac & Outlawz')는 단어 단위 포함 관계면 같은 아티스트로 본다."""
    if ours and theirs and (f" {ours} " in f" {theirs} " or f" {theirs} " in f" {ours} "):
        return 1.0
    return SequenceMatcher(None, ours, theirs).ratio()


class PreviewSource:
    def __init__(self, http: PoliteSession | None = None):
        self.http = http or PoliteSession(min_interval=3.0)
        self.cache_dir = path("cache_dir") / "previews"

    def cached(self, item_id: str) -> dict | None:
        p = self.cache_dir / f"{item_id}.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None

    def get(self, item: dict, retry_missing: bool = False) -> dict:
        """{available, album, tracks[], attribution}. 결과는 찾지 못한 경우도 캐시한다 (retry_missing 이면 다시 찾는다)."""
        hit = self.cached(item["id"])
        if hit is not None and (hit["available"] or not retry_missing):
            return hit
        result = self._fetch(item)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        (self.cache_dir / f"{item['id']}.json").write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
        return result

    def _artist_albums(self, artist: str) -> list[dict]:
        """아티스트의 iTunes 디스코그래피 (키워드 검색 색인에서 빠진 앨범도 여기엔 있다). 아티스트별로 캐시한다."""
        key = re.sub(r"[^a-z0-9]+", "_", _norm(artist))
        p = self.cache_dir / "_artists" / f"{key}.json"
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
        res = self.http.get_json(SEARCH, {"term": artist, "entity": "musicArtist", "country": COUNTRY, "limit": 5})
        names = [_norm(artist), *ARTIST_ALIASES.get(_norm(artist), [])]
        found = [a for a in res.get("results", []) if max(_artist_sim(n, _norm(a.get("artistName", ""))) for n in names) >= MIN_ARTIST]
        albums = []
        if found:
            res = self.http.get_json(LOOKUP, {"id": found[0]["artistId"], "entity": "album", "country": COUNTRY, "limit": 200})
            albums = [a for a in res.get("results", []) if a.get("wrapperType") == "collection"]
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(albums, ensure_ascii=False), encoding="utf-8")
        return albums

    def _ranked(self, item: dict, cands: list[dict]) -> list[tuple[float, dict]]:
        # 점수가 같으면 이름이 짧은 쪽(디럭스 · 보너스판보다 원판)을 먼저
        ranked = sorted(((score(item, c), c) for c in cands), key=lambda x: (-x[0], len(x[1].get("collectionName", ""))))
        return [r for r in ranked if r[0] >= MIN_SCORE]

    def _tracks(self, collection_id: int) -> list[dict]:
        res = self.http.get_json(LOOKUP, {"id": collection_id, "entity": "song", "country": COUNTRY})
        return sorted(
            (t for t in res.get("results", []) if t.get("wrapperType") == "track" and t.get("previewUrl")),
            key=lambda t: (t.get("discNumber", 1), t.get("trackNumber", 0)),
        )

    def _fetch(self, item: dict) -> dict:
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        empty = {"available": False, "album": None, "tracks": [], "attribution": ATTRIBUTION, "fetched_at": now}
        ranked = self._ranked(item, self._artist_albums(item["artists"][0]))
        # 디스코그래피에서 못 찾으면 키워드 검색 (아티스트+제목 → 제목만)
        for term in ((f"{item['artists'][0]} {item['title']}", item["title"]) if not ranked else ()):
            res = self.http.get_json(SEARCH, {"term": term, "entity": "album", "country": COUNTRY, "limit": 25})
            if ranked := self._ranked(item, res.get("results", [])):
                break
        # 같은 앨범이 판본(Explicit · Clean · 지역판)별로 여러 개라 미리듣기가 없는 판본도 있다 → 상위 3개까지 시도
        best_score, album, tracks = None, None, []
        seen = set()
        for s, cand in ranked:
            if cand["collectionId"] in seen or len(seen) >= 3:
                continue
            seen.add(cand["collectionId"])
            if tracks := self._tracks(cand["collectionId"]):
                best_score, album = s, cand
                break
        if not tracks:
            return empty
        return {
            "available": True,
            "album": {"name": album["collectionName"], "artist": album.get("artistName", ""),
                      "url": album.get("collectionViewUrl", ""), "match_score": best_score},
            "tracks": [
                {"n": t.get("trackNumber"), "disc": t.get("discNumber", 1), "title": t["trackName"],
                 "artist": t.get("artistName", ""), "duration_ms": t.get("trackTimeMillis"),
                 "preview_url": t["previewUrl"], "url": t.get("trackViewUrl", "")}
                for t in tracks
            ],
            "attribution": ATTRIBUTION,
            "fetched_at": now,
        }
