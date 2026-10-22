"""샘플 계보 (도메인 특화 기능, F2010 확장).

힙합은 샘플링으로 만든다. MusicBrainz 의 곡 단위 샘플 관계(CC0)로
  앨범 → 수록곡 → 샘플 원곡 → 같은 원곡을 쓴 크레이트 속 다른 앨범
을 잇고, 크레이트 전체에서 가장 많이 샘플링된 원곡을 센다.

데이터는 새로 수집하지 않는다. 앨범 자체 문서로 이미 받아 둔 MusicBrainz 수록곡 문서(data/cache/musicbrainz)를
다시 읽어 곡 단위 구조로 되돌린다(parse_release_text). 일괄 수집이 진행 중일 수 있으므로 색인은 2분마다 새로 만든다.
화면에 보이는 모든 관계는 MusicBrainz 원문 링크로 확인할 수 있다.
"""
import json
import re
import threading
import time
from dataclasses import dataclass, field

from crate.collect.musicbrainz import parse_release_text
from crate.core.config import path
from crate.data_prep import domain

REFRESH_SEC = 120
MAX_SHARED = 6          # 원곡 하나에 보여줄 '같은 원곡을 쓴 다른 앨범' 수


def original_key(artist: str, title: str) -> str:
    """원곡 식별용 정규화: 대소문자 · 공백 · 아포스트로피 표기 차이를 무시한다."""
    norm = lambda s: re.sub(r"\s+", " ", s.replace("’", "'").strip().lower())  # noqa: E731
    return f"{norm(artist)} – {norm(title)}"


@dataclass
class _Index:
    built_at: float = 0.0
    albums: dict[str, dict] = field(default_factory=dict)        # item_id → {"url", "tracks"}
    users: dict[str, list[dict]] = field(default_factory=dict)   # 원곡 키 → [{"item_id", "track"}]
    names: dict[str, dict] = field(default_factory=dict)         # 원곡 키 → {"artist", "title"} (처음 본 표기)


_index = _Index()
_lock = threading.Lock()


def _build() -> _Index:
    idx = _Index(built_at=time.time())
    cache = path("cache_dir") / "musicbrainz"
    for item in domain.load_items():
        rg = domain.item_release_group(item)
        p = cache / f"{rg}.json" if rg else None
        if not p or not p.exists():
            continue
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        tracks = parse_release_text(doc.get("text", ""))
        idx.albums[item["id"]] = {"url": doc.get("url", ""), "tracks": tracks}
        for t in tracks:
            for s in t["samples"]:
                key = original_key(s["artist"], s["title"])
                idx.names.setdefault(key, s)
                uses = idx.users.setdefault(key, [])
                if not any(u["item_id"] == item["id"] and u["track"] == t["title"] for u in uses):
                    uses.append({"item_id": item["id"], "track": t["title"]})
    return idx


def index() -> _Index:
    global _index
    with _lock:
        if time.time() - _index.built_at > REFRESH_SEC:
            _index = _build()
        return _index


def lineage(item_id: str) -> dict | None:
    """앨범 1장의 샘플 계보. MusicBrainz 수록곡 문서가 아직 없으면 None."""
    idx = index()
    album = idx.albums.get(item_id)
    if album is None:
        return None
    tracks = []
    for t in album["tracks"]:
        if not t["samples"] and not t["sampled_by"]:
            continue
        samples = []
        for s in t["samples"]:
            key = original_key(s["artist"], s["title"])
            others = [u for u in idx.users.get(key, []) if u["item_id"] != item_id]
            samples.append({**s, "key": key, "shared": others[:MAX_SHARED], "shared_total": len(others)})
        tracks.append({"number": t["number"], "title": t["title"], "producers": t["credits"].get("프로듀서", []),
                       "samples": samples, "sampled_by": t["sampled_by"]})
    return {
        "item_id": item_id,
        "source_url": album["url"],
        "tracks": tracks,
        "stats": {
            "tracks_total": len(album["tracks"]),
            "tracks_with_samples": sum(1 for t in tracks if t["samples"]),
            "samples": sum(len(t["samples"]) for t in tracks),
            "shared": sum(1 for t in tracks for s in t["samples"] if s["shared_total"]),
        },
    }


def top_originals(limit: int = 15) -> dict:
    """크레이트에서 가장 많은 앨범이 샘플링한 원곡 (앨범 수 기준)."""
    idx = index()
    ranked = sorted(idx.users.items(), key=lambda kv: (-len({u["item_id"] for u in kv[1]}), kv[0]))
    return {
        "albums_indexed": len(idx.albums),
        "albums_with_samples": sum(1 for a in idx.albums.values() if any(t["samples"] for t in a["tracks"])),
        "originals": [
            {**idx.names[key], "key": key, "albums": len({u["item_id"] for u in uses}), "uses": uses[:12]}
            for key, uses in ranked[:limit]
        ],
    }


def original(key: str) -> dict | None:
    """샘플 원곡 1곡: 크레이트에서 그 원곡을 쓴 곡 전체 (발매 연도 순, 곡의 프로듀서 포함)."""
    idx = index()
    uses = idx.users.get(key)
    if not uses:
        return None
    by_id = domain.items_by_id()
    rows = []
    for u in uses:
        album = idx.albums.get(u["item_id"], {})
        track = next((t for t in album.get("tracks", []) if t["title"] == u["track"]), None)
        rows.append({**u, "producers": (track or {}).get("credits", {}).get("프로듀서", []),
                     "year": by_id.get(u["item_id"], {}).get("year")})
    rows.sort(key=lambda r: (r["year"] or 9999, r["track"]))
    return {**idx.names[key], "key": key, "albums": len({r["item_id"] for r in rows}), "uses": rows,
            "years": [rows[0]["year"], rows[-1]["year"]] if rows[0]["year"] else None}
