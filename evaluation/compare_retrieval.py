"""검색 방식 비교 (F2014): 같은 질문에 유사도 검색과 MMR 을 적용해 근거 목록이 어떻게 달라지는지 본다.
Top-k 를 바꿨을 때의 차이(검증 4.3)도 함께 기록한다.

지표
- 서로 다른 문서 수 / 섹션 수 : 근거가 한 문서 · 한 섹션에 몰리는지
- 중복도 : 고른 청크끼리의 평균 코사인 유사도 (낮을수록 서로 다른 내용)
- 겹침   : 두 방식이 공통으로 고른 청크 수

실행:
  python -m evaluation.compare_retrieval                 # questions.json 전체
  python -m evaluation.compare_retrieval --ids q2 q5 --top-k 6 --fetch-k 30 --lambda 0.5
결과: docs/eval/retrieval_comparison.md
"""
import argparse
import math
import sys
from datetime import datetime

from crate.collect import pipeline
from crate.core.config import settings
from crate.core.llm import MissingApiKeyError
from evaluation.common import find_item, load_questions, md_cell, out_path
from crate.rag import retrieve
from crate.vectorstore import store


def cosine(a, b) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def redundancy(ids: list[str]) -> float:
    if len(ids) < 2:
        return 0.0
    res = store.raw_collection("docs").get(ids=ids, include=["embeddings"])
    vecs = list(res["embeddings"])
    pairs = [(i, j) for i in range(len(vecs)) for j in range(i + 1, len(vecs))]
    return sum(cosine(vecs[i], vecs[j]) for i, j in pairs) / len(pairs)


def describe(chunks: list[dict]) -> dict:
    ids = [c["id"] for c in chunks]
    return {
        "ids": ids,
        "docs": len({c["metadata"]["doc_id"] for c in chunks}),
        "sections": len({(c["metadata"]["doc_id"], c["metadata"].get("section")) for c in chunks}),
        "sources": sorted({c["metadata"]["source_type"] for c in chunks}),
        "redundancy": round(redundancy(ids), 3),
        "rows": [(c["metadata"]["doc_title"], c["metadata"].get("section", ""), c["metadata"]["source_type"]) for c in chunks],
    }


def run_one(q: dict, k: int) -> dict:
    item = find_item(q["album"])
    print(f"\n[{q['id']}] {item['title']} — {q['question']}")
    report = pipeline.collect_for_question(item, q["question"], progress=lambda m: print("   ·", m))
    sim = describe(retrieve.search_docs(item["id"], q["question"], k, "similarity"))
    mmr = describe(retrieve.search_docs(item["id"], q["question"], k, "mmr"))
    sweep = {}
    for kk in (3, 6, 10):
        d = describe(retrieve.search_docs(item["id"], q["question"], kk, "similarity"))
        sweep[kk] = {"docs": d["docs"], "sections": d["sections"], "redundancy": d["redundancy"]}
    overlap = len(set(sim["ids"]) & set(mmr["ids"]))
    print(f"   유사도: 문서 {sim['docs']} · 섹션 {sim['sections']} · 중복도 {sim['redundancy']}")
    print(f"   MMR   : 문서 {mmr['docs']} · 섹션 {mmr['sections']} · 중복도 {mmr['redundancy']}  (겹침 {overlap}/{k})")
    return {"q": q, "item": item, "sim": sim, "mmr": mmr, "overlap": overlap, "sweep": sweep,
            "collected": len(pipeline.collected_documents(item["id"])), "new_docs": len(report.indexed)}


def write_report(results: list[dict], k: int) -> None:
    cfg = settings()["retrieval"]
    lines = [
        "# 검색 방식 비교: 유사도 vs MMR (F2014)",
        "",
        f"- 생성: {datetime.now():%Y-%m-%d %H:%M}",
        f"- 근거 수(Top-k): {k} · MMR 후보(fetch_k): {cfg['mmr_fetch_k']} · λ(관련성 가중치): {cfg['mmr_lambda']}",
        f"- 임베딩: {settings()['llm']['embedding_model']} · 청크: {settings()['chunking']['chunk_size']}/{settings()['chunking']['chunk_overlap']}자",
        "- 중복도 = 고른 청크끼리의 평균 코사인 유사도 (낮을수록 서로 다른 내용을 담음)",
        "",
        "## 요약",
        "",
        "| 질문 | 앨범 | 유사도: 문서 / 섹션 / 중복도 | MMR: 문서 / 섹션 / 중복도 | 공통 청크 |",
        "|---|---|---|---|---|",
    ]
    for r in results:
        s, m = r["sim"], r["mmr"]
        lines.append(f"| {r['q']['id']} {md_cell(r['q']['question'], 40)} | {md_cell(r['item']['title'])} | "
                     f"{s['docs']} / {s['sections']} / {s['redundancy']} | {m['docs']} / {m['sections']} / {m['redundancy']} | {r['overlap']}/{k} |")
    if results:
        avg = lambda key, f: round(sum(r[key][f] for r in results) / len(results), 3)  # noqa: E731
        lines += ["", f"평균 — 유사도: 문서 {avg('sim', 'docs')} · 섹션 {avg('sim', 'sections')} · 중복도 {avg('sim', 'redundancy')} / "
                      f"MMR: 문서 {avg('mmr', 'docs')} · 섹션 {avg('mmr', 'sections')} · 중복도 {avg('mmr', 'redundancy')}"]
    lines += ["", "## Top-k 변화 (유사도 검색)", "", "| 질문 | k=3 문서/섹션/중복도 | k=6 | k=10 |", "|---|---|---|---|"]
    for r in results:
        cells = [f"{v['docs']}/{v['sections']}/{v['redundancy']}" for v in r["sweep"].values()]
        lines.append(f"| {r['q']['id']} | " + " | ".join(cells) + " |")
    for r in results:
        lines += ["", f"## {r['q']['id']}. {r['item']['title']} — {r['q']['question']}", "",
                  f"수집 문서 {r['collected']}건", "", "| 순위 | 유사도 검색 | MMR |", "|---|---|---|"]
        for i in range(max(len(r["sim"]["rows"]), len(r["mmr"]["rows"]))):
            cell = lambda rows: md_cell(f"{rows[i][0]} > {rows[i][1]} ({rows[i][2]})") if i < len(rows) else ""  # noqa: E731
            lines.append(f"| {i + 1} | {cell(r['sim']['rows'])} | {cell(r['mmr']['rows'])} |")
    path = out_path("retrieval_comparison.md")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n저장: {path}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="유사도 검색 vs MMR 비교")
    ap.add_argument("--ids", nargs="*", help="questions.json 의 질문 ID (기본: 전체)")
    ap.add_argument("--top-k", type=int, default=None)
    ap.add_argument("--fetch-k", type=int, default=None)
    ap.add_argument("--lambda", dest="lam", type=float, default=None)
    args = ap.parse_args()
    cfg = settings()["retrieval"]
    if args.fetch_k:
        cfg["mmr_fetch_k"] = args.fetch_k
    if args.lam is not None:
        cfg["mmr_lambda"] = args.lam
    k = args.top_k or cfg["top_k"]
    try:
        results = [run_one(q, k) for q in load_questions(args.ids) if q.get("answerable", True)]
    except MissingApiKeyError as e:
        print(e.USER_MESSAGE)
        sys.exit(1)
    write_report(results, k)


if __name__ == "__main__":
    main()
