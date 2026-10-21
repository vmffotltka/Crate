"""전체 앨범의 30초 미리듣기 정보를 미리 받아 캐시한다 (선택). 화면에서는 처음 여는 앨범만 즉석에서 찾는다.

iTunes Search API 호출 간격 3초 · 앨범당 최대 3회 → 300장 기준 약 30분. 이미 캐시된 앨범은 건너뛴다.

실행: python -m crate.data_prep.collect_previews [--limit N]
"""
import argparse
import sys
import time

from crate.core.jobs import JobProgress
from crate.data_prep import domain
from crate.data_prep.previews import PreviewSource


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--retry-missing", action="store_true", help="'없음'으로 캐시된 앨범을 다시 찾는다")
    args = ap.parse_args()
    items = domain.load_items()[: args.limit]
    src = PreviewSource()
    job = JobProgress("previews", "수록곡 30초 미리듣기 (iTunes)", len(items))
    found = tracks = 0
    t0 = time.time()
    for i, it in enumerate(items, 1):
        try:
            r = src.get(it, retry_missing=args.retry_missing)
        except Exception as exc:  # 네트워크 오류는 건너뛰고 다음 실행 때 다시 시도 (캐시에 남기지 않음)
            print(f"[{i:>3}/{len(items)}] {it['title'][:40]:40} 오류 {type(exc).__name__}", flush=True)
            job.tick(it["title"], error=True)
            continue
        found += r["available"]
        tracks += len(r["tracks"])
        job.tick(it["title"], albums=int(r["available"]), tracks=len(r["tracks"]))
        mark = f"{len(r['tracks']):>2}곡 · {r['album']['name'][:40]}" if r["available"] else "없음"
        print(f"[{i:>3}/{len(items)}] {it['title'][:40]:40} {mark}", flush=True)
    job.finish()
    print(f"\n미리듣기 있음 {found}/{len(items)}장 · {tracks}곡 · {time.time() - t0:.0f}초")


if __name__ == "__main__":
    main()
