"""아티스트 · 주요 프로듀서 문서(위키백과 영 · 한)를 수집 · 색인한다.

앨범 문서만으로는 "이 프로듀서는 어떤 사람이야", "이 래퍼의 다른 활동은" 같은 질문에 근거가 얕다.
아티스트(앨범 performer 전원)와 앨범 2장 이상에 참여한 프로듀서의 위키 문서를 범위 "E:<QID>" 로 한 번만 색인하고,
앨범 질문 때 그 앨범의 아티스트 · 프로듀서 범위를 함께 검색한다(앨범마다 중복 저장하지 않음).

실행: python -m crate.collect.ingest_entities [--min-producer-albums 2] [--limit N]
"""
import argparse
import sys
import time
from collections import Counter

from crate.collect import pipeline
from crate.collect.wikipedia import WikipediaSource
from crate.core.http import PoliteSession
from crate.core.jobs import JobProgress
from crate.core.llm import MissingApiKeyError
from crate.data_prep import domain

WIKIDATA_API = "https://www.wikidata.org/w/api.php"
VARIOUS_ARTISTS = "Q3108914"


def entity_targets(min_producer_albums: int) -> dict[str, str]:
    """{QID: 역할} — 아티스트 전원 + 앨범 N장 이상에 참여한 프로듀서."""
    items = domain.load_items()
    targets: dict[str, str] = {}
    for it in items:
        for q in it.get("artist_ids") or []:
            targets.setdefault(q, "artist")
    producers = Counter(q for it in items for q in set(it.get("producer_ids") or []))
    for q, n in producers.items():
        if n >= min_producer_albums:
            targets.setdefault(q, "producer")
    targets.pop(VARIOUS_ARTISTS, None)
    return targets


def wiki_titles(http: PoliteSession, qids: list[str]) -> dict[str, dict]:
    """{QID: {"name", "en", "ko"}} — Wikidata sitelinks 로 위키 문서 제목을 50개씩 조회."""
    out = {}
    for i in range(0, len(qids), 50):
        data = http.get_json(WIKIDATA_API, {
            "action": "wbgetentities", "ids": "|".join(qids[i:i + 50]), "props": "sitelinks|labels",
            "sitefilter": "enwiki|kowiki", "languages": "en|mul|ko", "format": "json", "maxlag": 5,
        })
        for q, e in data.get("entities", {}).items():
            links = e.get("sitelinks", {})
            labels = e.get("labels", {})
            name = (labels.get("en") or labels.get("mul") or labels.get("ko") or {}).get("value", q)
            out[q] = {"name": name, "en": links.get("enwiki", {}).get("title"), "ko": links.get("kowiki", {}).get("title")}
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="아티스트 · 프로듀서 문서 수집 · 색인")
    ap.add_argument("--min-producer-albums", type=int, default=2)
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()

    targets = entity_targets(args.min_producer_albums)
    log = pipeline.collect_log()
    todo = [q for q in targets if not log.item(f"{domain.ENTITY_PREFIX}{q}")["own"]][: args.limit]
    print(f"대상 {len(targets)}명 (아티스트 {sum(1 for r in targets.values() if r == 'artist')} · "
          f"프로듀서 {sum(1 for r in targets.values() if r == 'producer')}) · 이번에 수집 {len(todo)}명", flush=True)

    titles = wiki_titles(PoliteSession(min_interval=0.5), todo)
    wiki = WikipediaSource()
    job = JobProgress("entities", "아티스트 · 프로듀서 문서 수집 (위키백과)", len(todo))
    t0 = time.time()
    new_docs = new_chunks = 0
    for i, q in enumerate(todo, 1):
        info = titles.get(q, {"name": q})
        scope = {"id": f"{domain.ENTITY_PREFIX}{q}"}
        own = log.item(scope["id"])["own"]
        added = docs = 0
        try:
            for lang in ("en", "ko"):
                title = info.get(lang)
                if not title:
                    own.setdefault(lang, None)
                    continue
                doc = wiki.fetch(title, lang)
                if doc is None:
                    own[lang] = None
                    continue
                added += pipeline.index_document(scope, doc, f"({targets[q]})", own=True, scope_title=info["name"])
                own[lang] = doc.doc_id
                docs += 1
        except MissingApiKeyError as e:
            print(e.USER_MESSAGE)
            job.finish(failed=True)
            sys.exit(1)
        except Exception as exc:  # 다음 실행 때 다시
            print(f"[{i:>4}/{len(todo)}] {info['name'][:34]:34} 오류 {type(exc).__name__}", flush=True)
            job.tick(info["name"], error=True)
            continue
        log.save()
        new_docs += docs
        new_chunks += added
        job.tick(info["name"], docs=docs, chunks=added)
        print(f"[{i:>4}/{len(todo)}] {info['name'][:34]:34} {targets[q]:8} +{docs}문서 · {added}청크", flush=True)
    job.finish()
    print(f"\n새로 색인: 문서 {new_docs}개 · 청크 {new_chunks:,}개 · {time.time() - t0:.0f}초")


if __name__ == "__main__":
    main()
