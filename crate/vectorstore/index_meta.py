"""항목 메타데이터 색인 (F2001 · F2002, RAG 1).

실행:
  python -m crate.vectorstore.index_meta            # 색인 (API 키 필요)
  python -m crate.vectorstore.index_meta --dry-run  # 키 없이 색인 텍스트 확인 (검증 4.1)
"""
import argparse
import sys

from crate.core.llm import MissingApiKeyError
from crate.data_prep import domain

BATCH = 100


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="항목 메타데이터를 meta 컬렉션에 색인")
    ap.add_argument("--dry-run", action="store_true", help="색인하지 않고 텍스트만 확인")
    ap.add_argument("--show", default=None, help="색인 텍스트를 출력할 항목 제목(일부) 또는 ID")
    args = ap.parse_args()

    items = domain.load_items()
    if not items:
        print("항목 데이터가 없습니다. 먼저 `python -m crate.data_prep.collect_albums` 를 실행하세요.")
        sys.exit(1)

    texts = [domain.item_text(it) for it in items]
    lengths = sorted(len(t) for t in texts)
    print(f"항목 {len(items)}건 로드 · 색인 텍스트 길이 최소 {lengths[0]} / 중앙 {lengths[len(lengths) // 2]} / 최대 {lengths[-1]}자")

    if args.show or args.dry_run:
        key = (args.show or "").lower()
        sample = next((it for it in items if key and (key == it["id"].lower() or key in it["title"].lower())), items[0])
        print(f"\n--- 색인 텍스트 예시: {sample['id']} ---\n{domain.item_text(sample)}\n")
        print("--- 메타데이터 ---")
        print(domain.item_metadata(sample))
    if args.dry_run:
        return

    from langchain_core.documents import Document

    from crate.vectorstore import store

    try:
        vs = store.store("meta")
    except MissingApiKeyError as e:
        print(e.USER_MESSAGE)
        sys.exit(1)

    before = store.count("meta")
    docs = [Document(page_content=t, metadata=domain.item_metadata(it)) for t, it in zip(texts, items)]
    ids = [it["id"] for it in items]
    for i in range(0, len(docs), BATCH):
        vs.add_documents(docs[i : i + BATCH], ids=ids[i : i + BATCH])  # 같은 ID 는 upsert
        print(f"  색인 {min(i + BATCH, len(docs))}/{len(docs)}")
    after = store.count("meta")
    print(f"\n{store.collection_name('meta')}: {before}건 → {after}건 (항목 {len(items)}건)")
    if after != len(items):
        print("[warn] 색인 건수가 항목 수와 다릅니다.")


if __name__ == "__main__":
    main()
