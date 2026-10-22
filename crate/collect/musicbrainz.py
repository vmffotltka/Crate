"""MusicBrainz 수록곡 · 크레딧 출처 (F2016).

위키백과 평문 추출은 표를 버리므로 수록곡 목록 · 곡별 크레딧이 빠진다. 이 빈자리를 MusicBrainz 로 채운다.
- 앨범의 release group(Wikidata P436) → 공식 발매반 중 크레딧이 가장 풍부한 것을 고른다.
- 곡마다: 번호 · 제목 · 길이 · 참여 아티스트 · 프로듀서 · 샘플 원곡 · 이 곡을 샘플링한 곡

이용 조건: MusicBrainz 핵심 데이터(릴리스 · 레코딩 · 관계)는 CC0. 태그 · 평점 등 보조 데이터는 쓰지 않는다 (NF2007).
호출 예절: 초당 1회 이하, 연락처가 들어간 User-Agent (NF2006).
"""
import json
from datetime import datetime, timezone

from crate.collect.documents import SourceDocument
from crate.core.config import path
from crate.core.http import PoliteSession

API = "https://musicbrainz.org/ws/2"
SOURCE_TYPE = "musicbrainz"
RELEASE_INC = "recordings+artist-credits+labels+recording-level-rels+artist-rels+recording-rels"
PREFERRED_COUNTRIES = ("US", "XW", "GB")
MAX_RELEASES_TO_TRY = 2       # 크레딧 풍부도를 비교할 발매반 수 (호출 수와 균형)
MAX_SAMPLED_BY = 3            # '이 곡을 샘플링한 곡'은 많을 수 있어 몇 개만

CREDIT_LABELS = {"producer": "프로듀서", "performer": "참여", "vocal": "보컬", "instrument": "연주", "mix": "믹스"}


def _artist_credit(credits: list[dict]) -> str:
    return "".join(c.get("name", "") + c.get("joinphrase", "") for c in credits or [])


def _length(ms: int | None) -> str:
    if not ms:
        return ""
    s = round(ms / 1000)
    return f"{s // 60}:{s % 60:02d}"


def _release_rank(r: dict) -> tuple:
    """공식반 우선, 완전한 날짜 · 주요 국가 우선, 이른 발매 우선."""
    date = r.get("date") or "9999"
    return (r.get("status") != "Official", len(date) < 10, r.get("country") not in PREFERRED_COUNTRIES, date)


def _relation_count(release: dict) -> int:
    return sum(len(t["recording"].get("relations", [])) for m in release.get("media", []) for t in m.get("tracks", []))


def track_line(t: dict) -> str:
    rec = t["recording"]
    parts = [f"{t.get('number') or t['position']}. {t['title']}"]
    if _length(t.get("length")):
        parts[0] += f" ({_length(t['length'])})"
    credit = _artist_credit(t.get("artist-credit"))
    if credit:
        parts.append(f"아티스트: {credit}")
    by_role: dict[str, list[str]] = {}
    samples, sampled_by = [], []
    for rel in rec.get("relations", []):
        if rel.get("target-type") == "artist" and rel["type"] in CREDIT_LABELS:
            name = rel["artist"]["name"]
            role = CREDIT_LABELS[rel["type"]]
            if rel["type"] == "instrument" and rel.get("attributes"):
                name += f"({', '.join(rel['attributes'])})"
            by_role.setdefault(role, [])
            if name not in by_role[role]:
                by_role[role].append(name)
        elif rel.get("target-type") == "recording" and rel["type"] == "samples material":
            other = rel["recording"]
            label = f"{_artist_credit(other.get('artist-credit')) or '?'} – {other['title']}"
            (samples if rel.get("direction") == "forward" else sampled_by).append(label)
    for role in ("프로듀서", "참여", "보컬", "연주", "믹스"):
        if by_role.get(role):
            parts.append(f"{role}: {', '.join(by_role[role])}")
    if samples:
        parts.append(f"샘플 원곡: {'; '.join(samples)}")
    if sampled_by:
        parts.append(f"이 곡을 샘플링한 곡: {'; '.join(sampled_by[:MAX_SAMPLED_BY])}")
    return " | ".join(parts)


def parse_track_line(line: str) -> dict | None:
    """track_line 의 역: "2. N.Y. State of Mind (4:53) | 프로듀서: DJ Premier | 샘플 원곡: A – T; …" → dict.
    샘플 계보 화면이 캐시된 문서 텍스트에서 곡 단위 구조를 다시 꺼낼 때 쓴다."""
    head, *fields = line.split(" | ")
    if ". " not in head:
        return None
    number, _, title = head.partition(". ")
    if title.endswith(")") and " (" in title and ":" in title.rsplit(" (", 1)[1]:
        title = title.rsplit(" (", 1)[0]          # 끝의 길이 "(4:53)" 제거
    track = {"number": number.strip(), "title": title.strip(), "artist": "", "credits": {}, "samples": [], "sampled_by": []}

    def pairs(value: str) -> list[dict]:
        out = []
        for part in value.split("; "):
            artist, sep, song = part.partition(" – ")
            if sep and song.strip():
                out.append({"artist": artist.strip(), "title": song.strip()})
        return out

    for f in fields:
        key, _, value = f.partition(": ")
        if key == "아티스트":
            track["artist"] = value
        elif key == "샘플 원곡":
            track["samples"] = pairs(value)
        elif key == "이 곡을 샘플링한 곡":
            track["sampled_by"] = pairs(value)
        elif value:
            track["credits"][key] = [v.strip() for v in value.split(", ")]
    return track


def parse_release_text(text: str) -> list[dict]:
    """release_text 로 만든 문서 → 곡 목록 (머리말은 건너뛴다)."""
    _, _, body = text.partition("\n\n")
    return [t for t in (parse_track_line(l) for l in body.split("\n") if l.strip()) if t]


def release_text(album_title: str, artist: str, release: dict) -> str:
    """머리말(앨범 · 발매 정보) + 빈 줄 + 곡당 한 줄. 청커는 이 구조를 그대로 쓴다."""
    labels = sorted({li["label"]["name"] for li in release.get("label-info", []) if li.get("label")})
    tracks = [t for m in release.get("media", []) for t in m.get("tracks", [])]
    total = sum(t.get("length") or 0 for t in tracks)
    header = [
        f"앨범: {album_title} — {artist}",
        f"발매반: {release.get('date') or '날짜 미상'} · {release.get('country') or '국가 미상'} · {', '.join(labels) or '레이블 미상'}",
        f"수록곡: 총 {len(tracks)}곡" + (f", 러닝타임 {_length(total)}" if total else ""),
    ]
    return "\n".join(header) + "\n\n" + "\n".join(track_line(t) for t in tracks)


class MusicBrainzSource:
    def __init__(self, http: PoliteSession | None = None):
        self.http = http or PoliteSession(min_interval=1.1)  # MusicBrainz: 초당 1회 이하
        self.cache_dir = path("cache_dir") / "musicbrainz"

    def fetch(self, release_group: str, album_title: str, artist: str) -> SourceDocument | None:
        cached = self._read_cache(release_group)
        if cached:
            return cached
        rg = self.http.get_json(f"{API}/release-group/{release_group}", {"inc": "releases", "fmt": "json"})
        releases = sorted(rg.get("releases", []), key=_release_rank)[:MAX_RELEASES_TO_TRY]
        best = None
        for r in releases:
            full = self.http.get_json(f"{API}/release/{r['id']}", {"inc": RELEASE_INC, "fmt": "json"})
            if best is None or _relation_count(full) > _relation_count(best):
                best = full
        if not best or not best.get("media"):
            return None
        doc = SourceDocument(
            doc_id=f"mb-{release_group}",
            title=f"{album_title} 수록곡 · 크레딧",
            lang="",
            url=f"https://musicbrainz.org/release/{best['id']}",
            text=release_text(album_title, artist, best),
            fetched_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            source_type=SOURCE_TYPE,
        )
        self._write_cache(release_group, doc)
        return doc

    def cached(self, info: dict) -> SourceDocument | None:
        return self._read_cache(info["doc_id"].removeprefix("mb-"))

    def _cache_path(self, release_group: str):
        return self.cache_dir / f"{release_group}.json"

    def _read_cache(self, release_group: str) -> SourceDocument | None:
        p = self._cache_path(release_group)
        return SourceDocument(**json.loads(p.read_text(encoding="utf-8"))) if p.exists() else None

    def _write_cache(self, release_group: str, doc: SourceDocument) -> None:
        from dataclasses import asdict

        p = self._cache_path(release_group)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(asdict(doc), ensure_ascii=False), encoding="utf-8")
