"""전체 앨범의 앨범 문서(위키백과 한 · 영 + MusicBrainz 수록곡)를 미리 수집 · 색인한다.

질문마다 그때그때 모으는 방식(F2004)은 그대로 두고, 그 바탕이 되는 앨범 문서를 미리 깔아 둔다.
- 첫 질문의 대기 시간(문서 수집 10~15초)이 사라지고
- 어떤 앨범을 고르든 같은 깊이의 근거(앨범 문서 전문)를 갖고 시작한다.
이미 색인된 앨범 문서는 건너뛰므로 중간에 끊겨도 다시 실행하면 이어서 한다.

실행: python -m crate.collect.bulk_ingest [--limit N]
"""
import argparse
import sys
import time

from crate.collect import pipeline
from crate.collect.wikipedia import WikipediaSource
from crate.core.jobs import JobProgress
from crate.core.llm import MissingApiKeyError
from crate.data_prep import domain
from crate.vectorstore import store


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="앨범 문서 일괄 수집 · 색인")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--sources", default="wikipedia,musicbrainz",
                    help="수집할 출처 (쉼표로). 위키 · MusicBrainz 를 별도 프로세스로 나눠 돌리면 호출 제한이 독립이라 빨라진다")
    args = ap.parse_args()
    sources = tuple(s.strip() for s in args.sources.split(",") if s.strip())
    items = domain.load_items()[: args.limit]
    log = pipeline.collect_log()
    wiki = WikipediaSource()
    names = {"wikipedia": "위키백과", "musicbrainz": "MusicBrainz"}
    job = JobProgress(f"bulk_ingest_{'_'.join(sources)}",
                      f"앨범 문서 일괄 수집 ({' · '.join(names.get(s, s) for s in sources)})", len(items))
    t0 = time.time()
    new_docs = new_chunks = 0
    for i, it in enumerate(items, 1):
        report = pipeline.CollectReport(item_id=it["id"])
        try:
            pipeline.ensure_own_documents(it, report, wiki, progress=lambda _m: None, sources=sources)
        except MissingApiKeyError as e:
            print(e.USER_MESSAGE)
            job.finish(failed=True)
            sys.exit(1)
        except Exception as exc:  # 네트워크 오류 등은 건너뛰고 다음 실행 때 다시
            print(f"[{i:>3}/{len(items)}] {it['title'][:36]:36} 오류 {type(exc).__name__}", flush=True)
            job.tick(it["title"], error=True)
            continue
        log.save()
        added = sum(d["chunks"] for d in report.indexed)
        new_docs += len(report.indexed)
        new_chunks += added
        job.tick(it["title"], docs=len(report.indexed), chunks=added)
        mark = f"+{len(report.indexed)}문서 · {added}청크" if report.indexed else "이미 있음"
        print(f"[{i:>3}/{len(items)}] {it['title'][:36]:36} {mark}", flush=True)
    job.finish()
    total_docs = sum(len(v.get("docs", {})) for v in log.data.values())
    print(f"\n새로 색인: 문서 {new_docs}개 · 청크 {new_chunks:,}개 · {time.time() - t0:.0f}초")
    print(f"전체: 문서 {total_docs}개 · 청크 {store.count('docs'):,}개")


if __name__ == "__main__":
    main()
