"""빠른 실행 준비: 제출물에 담긴 수집 캐시로 빈 벡터 DB 를 채운다 (외부 수집 없이 임베딩만).

제출 zip 에는 벡터 DB(수백 MB)는 넣지 않고, 다시 만들 재료만 넣는다.
  - data/albums.json            앨범 메타데이터 2,000장
  - data/cache/                 위키 본문 · MusicBrainz 수록곡 · 미리듣기 · 커버 확인 결과
  - chroma_db/collect_log.json  어떤 문서가 어느 앨범(또는 인물) 범위에 들어가는지 · 검색어 기록

이 스크립트는 상태를 보고 필요한 것만 한다.
  1. API 키 · 벡터 DB 연결 확인
  2. 메타데이터 색인이 앨범 수보다 적으면 → 메타데이터 색인 (앨범 2,000건)
  3. 문서 색인이 비어 있으면 → 수집 기록 + 캐시로 문서 다시 색인 (병렬)
이미 채워져 있으면 아무것도 하지 않고 끝난다. 다시 실행해도 안전하다(같은 ID 는 덮어쓰기).

실행: python -m scripts.bootstrap   (run.ps1 이 자동으로 부른다)
"""
import subprocess
import sys
import time

from crate.core import llm
from crate.core.config import path, secrets
from crate.data_prep import domain


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    from crate.vectorstore import store

    t0 = time.perf_counter()
    if not secrets().has_api_key:
        print(llm.MissingApiKeyError.USER_MESSAGE)
        sys.exit(1)
    if not store.healthy():
        print("벡터 DB 에 연결하지 못했습니다. 먼저 Chroma 서버를 실행하세요: chroma run --path chroma_db --port 8001")
        sys.exit(1)

    items = domain.load_items()
    meta = store.count("meta")
    if meta < len(items):
        print(f"[1/2] 앨범 메타데이터 색인 {meta:,}/{len(items):,}건 → 색인합니다 (약 1분)")
        subprocess.run([sys.executable, "-m", "crate.vectorstore.index_meta"], check=True)
    else:
        print(f"[1/2] 앨범 메타데이터 색인 {meta:,}/{len(items):,}건 — 이미 완료")

    docs = store.count("docs")
    log_path = path("chroma_dir") / "collect_log.json"
    if not log_path.exists():
        print(f"[2/2] 문서 색인 청크 {docs:,}개 · 수집 기록(chroma_db/collect_log.json)이 없어 복원을 건너뜁니다. "
              "질문하면 그 앨범의 문서를 그때 수집합니다.")
    else:
        from crate.collect import reindex

        expected = reindex.expected_chunks()
        if docs >= expected * 0.99:   # 질문 중 추가 수집으로 기록보다 많을 수도 있다
            print(f"[2/2] 문서 색인 청크 {docs:,}/{expected:,}개 — 이미 완료")
        else:
            what = "비어 있습니다" if docs == 0 else f"{docs:,}/{expected:,}개로 덜 찼습니다 (이어서 채웁니다)"
            print(f"[2/2] 문서 색인이 {what} → 수집 캐시로 색인합니다 (외부 수집 없음, 임베딩만)")
            s = reindex.rebuild(workers=4, skip_existing=docs > 0)
            print(f"      새로 색인 {s['docs']:,}개 · 이미 있음 {s['kept']:,}개 · 청크 {store.count('docs'):,}개 · {s['seconds'] / 60:.1f}분"
                  + (f" · 캐시 없음 {s['skipped']}개" if s["skipped"] else ""))
            if s["failed"]:
                print(f"      [주의] {s['failed']}개 문서는 임베딩 서버 오류로 실패했습니다. 다시 실행하면 그 문서만 이어서 채웁니다.")
                sys.exit(2)

    print(f"\n준비 완료 ({time.perf_counter() - t0:.0f}초) · 메타데이터 {store.count('meta'):,}건 · 문서 청크 {store.count('docs'):,}개")


if __name__ == "__main__":
    main()
