"""곡 단위 위키 문서 수집: 샘플을 "어떻게" 썼는지에 대한 근거 보강.

MusicBrainz 는 "이 곡이 저 곡을 샘플링했다"는 관계만 있고, 드럼 브레이크인지 · 루프인지 같은 사용 방식은 없다.
그 내용은 주로 곡 단위 위키백과 문서에 있다.
  1) 원곡 문서 — "Funky Drummer", "Impeach the President" 처럼 많이 샘플링된 원곡의 문서에는 힙합에서 어떻게 쓰였는지가 나온다.
     → 원곡 범위 "S:<원곡 키>" 로 색인 (샘플 원곡 페이지 질문에서 검색)
  2) 힙합 곡 문서 — 샘플 관계가 있는 수록곡의 문서(Composition · Production 섹션)
     → 그 곡이 실린 앨범 범위로 색인 (앨범 질문 · 샘플 원곡 질문 모두에서 검색)

위키백과 검색 결과는 제목이 곡 제목과 같고(괄호 안 설명 제외), 아티스트 이름이 요약이나 괄호에 있을 때만 받는다.
이미 시도한 곡은 수집 기록에 남겨 다시 찾지 않는다(이어하기).

실행:
  python -m crate.collect.ingest_songs                    # 원곡(2장 이상이 쓴 것) + 힙합 곡 전부
  python -m crate.collect.ingest_songs --only originals --min-albums 3 --limit 50
"""
import argparse
import re
import sys
import time

from crate.collect import pipeline
from crate.collect.wikipedia import Candidate, WikipediaSource
from crate.core.jobs import JobProgress
from crate.core.llm import MissingApiKeyError
from crate.data_prep import domain
from crate.service import samples

SAMPLE_PREFIX = domain.SAMPLE_PREFIX
BAD_KINDS = ("album", "film", "band", "group", "rapper", "musician", "singer", "producer", "tv", "novel", "ep")


def _norm(s: str) -> str:
    s = s.replace("’", "'").replace("‐", "-").lower()
    s = re.sub(r"[\"“”'`.,!?:;()\[\]]", "", s)
    return re.sub(r"\s+", " ", s).strip()


def main_artist(credit: str) -> str:
    """'Main Source feat. Nas' → 'Main Source', 'The Honey Drippers' → 'Honey Drippers'."""
    a = re.split(r"\s+(?:feat\.?|ft\.?|featuring|&|and|x)\s+|,", credit, flags=re.I)[0].strip()
    return re.sub(r"^the\s+", "", a, flags=re.I)


def mentions(text: str, who: str) -> bool:
    """아티스트 이름이 낱말로 들어 있는지 ('nas' 가 'dynasty' 에 걸리지 않도록 단어 경계로)."""
    return bool(who) and re.search(rf"(?<![a-z0-9]){re.escape(who)}(?![a-z0-9])", _norm(text)) is not None


def is_song_page(summary: str) -> bool:
    """요약 첫 문장의 'is a/an/the …' 다음에 처음 나오는 명사로 판단한다.
    곡 · 싱글 · 레코드 · 연주곡이면 곡 문서, 앨범 · 밴드 · 영화면 아니다(예: "Are You Experienced is the debut studio album").
    "… is a funk record by Kool & the Gang from their 1973 album …" 처럼 뒤에 앨범이 나와도 먼저 나온 'record' 로 판단한다."""
    first = re.split(r"(?<=[.!?])\s", summary.strip(), maxsplit=1)[0].lower()
    m = re.search(r"\b(?:is|was|are)\s+(?:a|an|the)\b[^.;]{0,80}?\b(song|single|record|recording|track|instrumental|composition|"
                  r"b-side|album|ep|mixtape|band|group|duo|soundtrack|film|rapper|musician)\b", first)
    if not m:
        return True
    return m.group(1) in ("song", "single", "record", "recording", "track", "instrumental", "composition", "b-side")


def title_variants(song: str) -> set[str]:
    """MusicBrainz 곡 제목의 덧붙은 부분을 뗀 형태들: 'Funky Drummer, Part 1' → 'Funky Drummer',
    'Memory Lane (Sittin’ in da Park)' → 'Memory Lane', 'Change the Beat (French Rap)' → 'Change the Beat'."""
    out = {song}
    out.add(re.sub(r",?\s*(?:pt\.?|part)\s*\d+\s*$", "", song, flags=re.I))
    out.add(re.sub(r"\s*\([^)]*\)\s*$", "", song))
    out.add(re.split(r"\s+[-–]\s+", song)[0])
    return {_norm(x) for x in out if x.strip()}


def pick(cands: list[Candidate], song: str, artist: str, wiki: WikipediaSource | None = None):
    """곡 문서로 볼 수 있는 첫 후보 → (후보, 이미 받은 문서 또는 None).
    제목(괄호 앞)이 곡 제목(덧붙은 부분을 뗀 형태 포함)과 같아야 하고, 아티스트가 요약 · 괄호에 있거나
    (커버 · 리메이크처럼 요약에 원작자만 나오는 경우) 본문에 나와야 한다."""
    wants, who = title_variants(song), _norm(main_artist(artist))
    for c in cands:
        m = re.match(r"^(.*?)\s*\(([^)]*)\)\s*$", c.title)
        base, kind = (m.group(1), m.group(2).lower()) if m else (c.title, "")
        if _norm(base) not in wants:
            continue
        if kind and any(k in kind.split() for k in BAD_KINDS) and "song" not in kind:
            continue
        if re.search(r"may (?:also )?refer to|disambiguation", c.snippet, re.I) or "disambiguation" in kind:
            continue   # 모호성 해소 문서: 목록에 그 곡이 있어도 곡 문서가 아니다
        if not is_song_page(c.snippet):
            continue   # 같은 제목의 앨범 문서 등 (예: "Are You Experienced" 는 앨범 문서)
        if not who or mentions(c.snippet, who) or mentions(kind, who):
            return c, None
        if wiki is not None:   # 요약에 없으면 본문까지 확인 (받은 문서는 그대로 다시 쓴다)
            doc = wiki.fetch(c.title, c.lang, pageid=c.pageid)
            if doc and mentions(doc.text, who):
                return c, doc
    return None, None


def _index(scope: dict, doc, query: str, scope_title: str | None = None) -> int:
    return pipeline.index_document(scope, doc, query, own=False, scope_title=scope_title)


def ingest_originals(wiki: WikipediaSource, min_albums: int, limit: int | None) -> None:
    idx = samples.index()
    log = pipeline.collect_log()
    ranked = sorted(idx.users.items(), key=lambda kv: -len({u["item_id"] for u in kv[1]}))
    targets = [(k, idx.names[k]) for k, uses in ranked if len({u["item_id"] for u in uses}) >= min_albums]
    todo = [(k, n) for k, n in targets if "en" not in log.item(f"{SAMPLE_PREFIX}{k}")["own"]][:limit]
    print(f"원곡 {len(targets)}곡(앨범 {min_albums}장 이상이 샘플링) · 이번에 찾을 곡 {len(todo)}곡", flush=True)
    job = JobProgress("songs_originals", "샘플 원곡 문서 수집 (위키백과)", len(todo))
    found = 0
    for i, (key, name) in enumerate(todo, 1):
        scope = {"id": f"{SAMPLE_PREFIX}{key}"}
        own = log.item(scope["id"])["own"]
        try:
            cand, doc = pick(wiki.search(f'"{name["title"]}" {main_artist(name["artist"])} song', "en", 5),
                             name["title"], name["artist"], wiki)
            if cand and doc is None:
                doc = wiki.fetch(cand.title, "en", pageid=cand.pageid)
            if doc and len(doc.text) >= 300:
                n = _index(scope, doc, f"원곡 문서: {name['title']}", scope_title=f"{name['artist']} – {name['title']}")
                own["en"] = doc.doc_id
                found += 1
                job.tick(name["title"], docs=1, chunks=n)
                print(f"[{i:>4}/{len(todo)}] {name['title'][:34]:34} → {doc.title[:40]} · {n}청크", flush=True)
            else:
                own["en"] = None
                job.tick(name["title"])
        except MissingApiKeyError:
            raise
        except Exception as exc:  # 다음 실행 때 다시
            job.tick(name["title"], error=True)
            print(f"[{i:>4}/{len(todo)}] {name['title'][:34]:34} 오류 {type(exc).__name__}", flush=True)
            continue
        if i % 10 == 0:
            log.save()
    log.save()
    job.finish()
    print(f"원곡 문서 {found}/{len(todo)}곡 색인", flush=True)


def ingest_tracks(wiki: WikipediaSource, limit: int | None) -> None:
    idx = samples.index()
    log = pipeline.collect_log()
    by_id = domain.items_by_id()
    targets = [(album_id, t) for album_id, album in idx.albums.items() for t in album["tracks"] if t["samples"]]
    todo = [(a, t) for a, t in targets if not log.has_query(a, "en", f"track:{t['title']}")][:limit]
    print(f"샘플 관계가 있는 수록곡 {len(targets)}곡 · 이번에 찾을 곡 {len(todo)}곡", flush=True)
    job = JobProgress("songs_tracks", "힙합 곡 문서 수집 (위키백과)", len(todo))
    found = 0
    for i, (album_id, t) in enumerate(todo, 1):
        item = by_id[album_id]
        artist = t["artist"] or item["artists"][0]
        try:
            cand, doc = pick(wiki.search(f'"{t["title"]}" {main_artist(artist)} song', "en", 5), t["title"], artist, wiki)
            selected = []
            if cand and cand.doc_id not in log.docs(album_id):
                doc = doc or wiki.fetch(cand.title, "en", pageid=cand.pageid)
                if doc and len(doc.text) >= 300:
                    n = _index(item, doc, f"수록곡 문서: {t['title']}")
                    selected.append(doc.doc_id)
                    found += 1
                    print(f"[{i:>4}/{len(todo)}] {item['title'][:22]:22} | {t['title'][:28]:28} → {doc.title[:34]} · {n}청크", flush=True)
            log.add_query(album_id, "en", f"track:{t['title']}", selected, [])
            job.tick(t["title"], docs=len(selected))
        except MissingApiKeyError:
            raise
        except Exception as exc:
            job.tick(t["title"], error=True)
            print(f"[{i:>4}/{len(todo)}] {t['title'][:34]:34} 오류 {type(exc).__name__}", flush=True)
            continue
        if i % 10 == 0:
            log.save()
    log.save()
    job.finish()
    print(f"곡 문서 {found}/{len(todo)}곡 색인", flush=True)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="곡 단위 위키 문서 수집 (샘플 사용 방식 근거)")
    ap.add_argument("--only", choices=["originals", "tracks"], default=None)
    ap.add_argument("--min-albums", type=int, default=2, help="원곡: 크레이트에서 이 수 이상의 앨범이 샘플링한 원곡만")
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()
    wiki = WikipediaSource()
    t0 = time.time()
    try:
        if args.only in (None, "originals"):
            ingest_originals(wiki, args.min_albums, args.limit)
        if args.only in (None, "tracks"):
            ingest_tracks(wiki, args.limit)
    except MissingApiKeyError as e:
        print(e.USER_MESSAGE)
        sys.exit(1)
    print(f"\n완료 · {time.time() - t0:.0f}초")


if __name__ == "__main__":
    main()
