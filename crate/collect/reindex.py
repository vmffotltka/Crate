"""수집한 문서를 현재 청크 설정으로 다시 색인한다 (검증 4.2: 청크 크기 · 중복 길이 변경 효과 확인).

본문은 디스크 캐시에서 읽으므로 외부 문서 출처를 다시 호출하지 않는다. 임베딩만 다시 계산한다.

실행:
  python -m crate.collect.reindex                              # settings.json 값으로
  RAG_CHUNKING__CHUNK_SIZE=500 RAG_CHUNKING__CHUNK_OVERLAP=100 python -m crate.collect.reindex
"""
import sys

from crate.collect import pipeline
from crate.collect.musicbrainz import MusicBrainzSource
from crate.collect.wikipedia import WikipediaSource
from crate.core.config import settings
from crate.core.llm import MissingApiKeyError
from crate.data_prep import domain


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    import argparse

    from crate.vectorstore import store

    ap = argparse.ArgumentParser(description="수집 문서 재색인")
    ap.add_argument("--reset", action="store_true", help="문서 컬렉션을 통째로 지우고 캐시에서 다시 만든다 (색인 손상 복구)")
    args = ap.parse_args()
    if args.reset:
        store.reset("docs")
        print("문서 컬렉션을 비우고 다시 만듭니다.")
    cfg = settings()["chunking"]
    sources = {"wikipedia": WikipediaSource(), "musicbrainz": MusicBrainzSource()}
    by_id = domain.items_by_id()
    log = pipeline.collect_log()
    print(f"청크 설정: {cfg['chunk_size']}자 / 중복 {cfg['chunk_overlap']}자\n")
    before_total = after_total = 0
    try:
        for item_id, entry in log.data.items():
            item = by_id.get(item_id)
            if not item:
                continue
            for doc_id, info in list(entry.get("docs", {}).items()):
                src = sources.get(info.get("source_type", "wikipedia"))
                doc = src.cached({**info, "doc_id": doc_id}) if src else None
                if doc is None:
                    print(f"  [skip] 캐시 없음: {info['title']}")
                    continue
                before = info["chunks"]
                after = pipeline.index_document(item, doc, info["query"], own=info.get("own", False))
                before_total, after_total = before_total + before, after_total + after
                print(f"  {item['title'][:28]:<28} | {info['title'][:36]:<36} | {before:>4} → {after:>4}")
    except MissingApiKeyError as e:
        print(e.USER_MESSAGE)
        sys.exit(1)
    log.save()
    print(f"\n전체 청크: {before_total} → {after_total}")


if __name__ == "__main__":
    main()
