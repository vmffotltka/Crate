"""수집한 문서를 현재 청크 설정으로 다시 색인한다.

- 검증 4.2: 청크 크기 · 중복 길이를 바꿔 다시 색인하면 청크 수가 어떻게 달라지는지 확인
- 빠른 실행(scripts/bootstrap.py): 제출물에 담긴 수집 캐시 + 수집 기록으로 빈 DB 를 채운다

본문은 디스크 캐시(data/cache)에서 읽으므로 외부 문서 출처를 다시 호출하지 않는다. 임베딩만 다시 계산한다.
앨범 범위 문서와 아티스트 · 프로듀서 범위(E:<QID>) 문서를 모두 다시 만든다.

실행:
  python -m crate.collect.reindex                              # settings.json 값으로
  python -m crate.collect.reindex --reset --workers 8          # 문서 컬렉션을 비우고 캐시에서 다시 만든다
  RAG_CHUNKING__CHUNK_SIZE=500 RAG_CHUNKING__CHUNK_OVERLAP=100 python -m crate.collect.reindex
"""
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Callable

from crate.collect import pipeline
from crate.collect.musicbrainz import MusicBrainzSource
from crate.collect.wikipedia import WikipediaSource
from crate.core.config import settings
from crate.core.llm import MissingApiKeyError
from crate.data_prep import domain


def _jobs() -> list[tuple[dict, str, dict, str | None]]:
    """(범위 항목, 문서 ID, 기록, 범위 이름) 목록. 범위 항목은 앨범이거나 {"id": "E:<QID>"}."""
    by_id = domain.items_by_id()
    out = []
    for scope_id, entry in pipeline.collect_log().data.items():
        if scope_id.startswith((domain.ENTITY_PREFIX, domain.SAMPLE_PREFIX)):
            scope, scope_title = {"id": scope_id}, None   # 인물 문서: 범위 이름은 문서 제목을 쓴다
        elif scope_id in by_id:
            scope, scope_title = by_id[scope_id], None
        else:
            continue
        for doc_id, info in entry.get("docs", {}).items():
            out.append((scope, doc_id, info, scope_title))
    return out


def expected_chunks() -> int:
    """수집 기록에 적힌 문서 청크 수의 합 (빈 DB 를 다 채웠는지 판단하는 기준)."""
    return sum(info.get("chunks", 0) for _, _, info, _ in _jobs())


TRANSIENT = ("Timeout", "RateLimit", "APIConnection", "InternalServer", "ServiceUnavailable", "BadGateway")


def _with_retry(fn, tries: int = 4):
    """임베딩 게이트웨이의 일시적 오류(시간 초과 · 요청 제한 · 연결 끊김)는 잠깐 기다렸다 다시 한다."""
    for attempt in range(tries):
        try:
            return fn()
        except MissingApiKeyError:
            raise
        except Exception as exc:  # openai 예외 종류가 버전마다 달라 이름으로 가른다
            if attempt == tries - 1 or not any(t in type(exc).__name__ for t in TRANSIENT):
                raise
            time.sleep(3 * 2 ** attempt)   # 3 · 6 · 12초


BATCH_CHUNKS = 200   # 한 번의 임베딩 · 저장 요청에 담을 청크 수 (문서 단위로 묶는다)


def rebuild(workers: int = 4, progress: Callable[[str], None] = print, verbose: bool = False,
            skip_existing: bool = False) -> dict:
    """수집 기록의 모든 문서를 캐시에서 읽어 다시 색인한다.

    문서마다 임베딩을 따로 부르면 요청이 수천 번이라 네트워크 왕복이 대부분의 시간을 쓴다.
    그래서 ① 캐시 읽기 · 청킹을 먼저 모두 하고 ② 여러 문서의 청크를 약 200개씩 묶어 ③ 묶음 단위로 병렬 색인한다.
    skip_existing: 이미 기록된 청크 수만큼 DB 에 있는 문서는 건너뛴다(중간에 끊긴 복원을 이어서 할 때).
    반환: {"docs", "kept", "skipped", "failed", "chunks_before", "chunks_after", "seconds"}"""
    from collections import Counter
    from concurrent.futures import as_completed

    from crate.vectorstore import store

    sources = {"wikipedia": WikipediaSource(), "musicbrainz": MusicBrainzSource()}
    jobs = _jobs()
    t0 = time.perf_counter()
    stats = {"docs": 0, "kept": 0, "skipped": 0, "failed": 0, "chunks_before": 0, "chunks_after": 0}

    present = Counter()
    if skip_existing:   # DB 에 이미 들어 있는 (범위, 문서)별 청크 수를 한 번에 센다
        col = store.raw_collection("docs")
        rows = col.get(include=["metadatas"]) if col is not None else {"metadatas": []}
        present.update((m.get("item_id"), m.get("doc_id")) for m in rows["metadatas"] if m)

    prepared = []   # (범위 ID, 문서 ID, 청크들, ID들, 기록, 원래 청크 수)
    for scope, doc_id, info, scope_title in jobs:
        if skip_existing and info.get("chunks") and present[(scope["id"], doc_id)] >= info["chunks"]:
            stats["kept"] += 1
            stats["chunks_after"] += info["chunks"]
            continue
        src = sources.get(info.get("source_type", "wikipedia"))
        doc = src.cached({**info, "doc_id": doc_id}) if src else None
        if doc is None:
            stats["skipped"] += 1
            if verbose:
                progress(f"  [skip] 캐시 없음: {info['title']}")
            continue
        title = scope_title or (doc.title if scope["id"].startswith((domain.ENTITY_PREFIX, domain.SAMPLE_PREFIX)) else None)
        documents, ids, entry = pipeline.prepare_document(scope, doc, info["query"], own=info.get("own", False), scope_title=title)
        if documents:
            prepared.append((scope["id"], doc_id, documents, ids, entry, info.get("chunks", 0)))
    progress(f"  준비: 색인할 문서 {len(prepared):,}개 · 청크 {sum(len(x[2]) for x in prepared):,}개"
             + (f" (이미 있음 {stats['kept']:,}개 건너뜀)" if stats["kept"] else ""))

    batches, current, size = [], [], 0
    for pr in prepared:
        current.append(pr)
        size += len(pr[2])
        if size >= BATCH_CHUNKS:
            batches.append(current)
            current, size = [], 0
    if current:
        batches.append(current)

    def send(batch):
        docs = [d for pr in batch for d in pr[2]]
        ids = [i for pr in batch for i in pr[3]]
        _with_retry(lambda: store.store("docs").add_documents(docs, ids=ids))   # 같은 ID 는 덮어쓰기(upsert)
        return batch

    log = pipeline.collect_log()
    done_batches = 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(send, b): b for b in batches}
        for fut in as_completed(futures):
            batch = futures[fut]
            try:
                fut.result()
            except MissingApiKeyError:
                raise
            except Exception as exc:  # 이 묶음의 문서만 실패로 남긴다 (다시 실행하면 이어서 채운다)
                stats["failed"] += len(batch)
                progress(f"  [실패] 문서 {len(batch)}개 묶음 ({type(exc).__name__}) — 다시 실행하면 이어서 채웁니다")
                continue
            for scope_id, doc_id, documents, _, entry, before in batch:
                log.docs(scope_id)[doc_id] = entry
                stats["docs"] += 1
                stats["chunks_before"] += before
                stats["chunks_after"] += len(documents)
            done_batches += 1
            if done_batches % 20 == 0 or done_batches == len(batches):
                rate = done_batches / max(time.perf_counter() - t0, 1e-6)
                progress(f"  묶음 {done_batches:,}/{len(batches):,} · 청크 {stats['chunks_after']:,}"
                         f" · 남은 시간 약 {round((len(batches) - done_batches) / rate / 60, 1)}분")
    log.save()
    stats["seconds"] = round(time.perf_counter() - t0, 1)
    return stats


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    import argparse

    from crate.vectorstore import store

    ap = argparse.ArgumentParser(description="수집 문서 재색인")
    ap.add_argument("--reset", action="store_true", help="문서 컬렉션을 통째로 지우고 캐시에서 다시 만든다 (색인 손상 복구)")
    ap.add_argument("--workers", type=int, default=4, help="동시에 보낼 색인 묶음 수 (임베딩 호출 병렬)")
    ap.add_argument("--resume", action="store_true", help="이미 다 들어 있는 문서는 건너뛴다 (끊긴 복원 이어서 하기)")
    ap.add_argument("--verbose", action="store_true", help="문서마다 청크 수 변화를 출력")
    args = ap.parse_args()
    if args.reset:
        store.reset("docs")
        print("문서 컬렉션을 비우고 다시 만듭니다.")
    cfg = settings()["chunking"]
    print(f"청크 설정: {cfg['chunk_size']}자 / 중복 {cfg['chunk_overlap']}자\n")
    try:
        s = rebuild(args.workers, verbose=args.verbose, skip_existing=args.resume)
    except MissingApiKeyError as e:
        print(e.USER_MESSAGE)
        sys.exit(1)
    print(f"\n새로 색인 {s['docs']:,}개 · 이미 있음 {s['kept']:,}개 · 캐시 없음 {s['skipped']}개 · 실패 {s['failed']}개"
          f" · 전체 청크 {s['chunks_before']:,} → {s['chunks_after']:,} · {s['seconds']}초")


if __name__ == "__main__":
    main()
