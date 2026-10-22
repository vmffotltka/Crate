"""검색 벤치마크: 질문마다 '답이 든 청크'가 Top-k 안에 들어오는지 (F2014 보강, 검증 4.5).

retrieval_cases.json 의 질문을 같은 수집 문서에서 여러 검색 구성으로 검색해 비교한다.
  - 한국어 질문만         : 질문 하나로 유사도 검색 (출발점)
  - + 영어 검색문 · min   : 한국어 질문 + 영어 검색문, 청크마다 더 가까운 거리
  - + 영어 검색문 · RRF   : 두 검색문의 순위를 1/(60+순위)로 합산
  - + 영어 검색문 · 교차  : 위 두 순위에서 번갈아 고름
  - 하이브리드 (기본값)   : 교차 + 어휘 검색(질문 속 이름 · 용어) 순위
  - 하이브리드 + MMR
지표
  - Hit@k   : 답이 든 청크가 Top-k 안에 하나라도 있는 질문 비율
  - MRR     : 첫 정답 청크 순위의 역수 평균 (높을수록 앞에 나옴)
  - 정답 청크 수 : Top-k 중 답이 든 청크 수 평균 (근거가 여러 개일수록 답변이 탄탄)

검색문 계획(영어 검색문 · 키워드)은 질문마다 한 번만 만들어 모든 구성에 같이 쓴다.
실행: python -m evaluation.benchmark_retrieval [--k 8] [--ids r1 r2]
결과: docs/eval/retrieval_benchmark.md, docs/eval/retrieval_benchmark.json
"""
import argparse
import json
import sys
from datetime import datetime

from crate.collect import pipeline
from crate.core import llm
from crate.core.config import ROOT, settings
from crate.core.llm import MissingApiKeyError
from crate.rag import retrieve
from evaluation.common import find_item, md_cell, out_path

CASES = ROOT / "evaluation" / "retrieval_cases.json"
VARIANTS = [
    ("ko", "한국어 질문만", dict(queries="ko", fusion="min", lexical=False, search_type="similarity")),
    ("min", "+ 영어 검색문 · min", dict(queries="both", fusion="min", lexical=False, search_type="similarity")),
    ("rrf", "+ 영어 검색문 · RRF", dict(queries="both", fusion="rrf", lexical=False, search_type="similarity")),
    ("interleave", "+ 영어 검색문 · 교차", dict(queries="both", fusion="interleave", lexical=False, search_type="similarity")),
    ("hybrid", "하이브리드 (기본값)", dict(queries="both", fusion="interleave", lexical=True, search_type="similarity")),
    ("hybrid_mmr", "하이브리드 + MMR", dict(queries="both", fusion="interleave", lexical=True, search_type="mmr")),
]


def load_cases(ids: list[str] | None) -> list[dict]:
    cases = json.loads(CASES.read_text(encoding="utf-8"))["cases"]
    return [c for c in cases if not ids or c["id"] in ids]


def is_answer(doc: dict, keys: list[str]) -> bool:
    text = doc["content"].lower()
    return any(k.lower() in text for k in keys)


def run_case(case: dict, k: int) -> dict:
    item = find_item(case["album"])
    plan = pipeline.extract_queries(item, case["question"])
    print(f"\n[{case['id']}] {item['title']} — {case['question']}\n   영어 검색문: {plan.rewrite_en} · 키워드: {plan.keywords}")
    row = {"id": case["id"], "album": item["title"], "question": case["question"], "answer_keys": case["answer_keys"],
           "rewrite_en": plan.rewrite_en, "keywords": plan.keywords, "variants": {}}
    for key, _, v in VARIANTS:
        queries = [case["question"]] if v["queries"] == "ko" else [case["question"], plan.rewrite_en]
        docs = retrieve.search_docs_multi(item["id"], queries, k, v["search_type"], fusion=v["fusion"],
                                          keywords=plan.keywords if v["lexical"] else None)
        ranks = [i + 1 for i, d in enumerate(docs) if is_answer(d, case["answer_keys"])]
        row["variants"][key] = {
            "hit_ranks": ranks,
            "top": [{"title": d["metadata"].get("title"), "section": d["metadata"].get("section"),
                     "lang": d["metadata"].get("lang"), "answer": is_answer(d, case["answer_keys"])} for d in docs],
        }
        print(f"   {key:11} 정답 청크 순위 {ranks}")
    return row


def summarize(rows: list[dict], k: int) -> dict:
    out = {}
    for key, _, _ in VARIANTS:
        ranks = [r["variants"][key]["hit_ranks"] for r in rows]
        out[key] = {
            "hit_at_3": round(sum(1 for x in ranks if x and x[0] <= 3) / len(rows), 3),
            "hit_at_k": round(sum(1 for x in ranks if x) / len(rows), 3),
            "mrr": round(sum(1 / x[0] for x in ranks if x) / len(rows), 3),
            "answer_chunks": round(sum(len(x) for x in ranks) / len(rows), 2),
        }
    return out


def write_report(rows: list[dict], k: int) -> None:
    s = settings()
    summary = summarize(rows, k)
    lines = [
        "# 검색 벤치마크: 답이 든 청크가 Top-k 에 들어오는가",
        "",
        f"- 생성: {datetime.now():%Y-%m-%d %H:%M}",
        f"- 질문 {len(rows)}개 · Top-k {k} · 임베딩 {s['llm']['embedding_model']} · 검색문 계획 모델 {llm.model_name('query')}",
        "- 정답 청크: 질문마다 정한 표현(answer_keys)이 들어 있는 청크 · 대소문자 무시",
        "- Hit@k: 정답 청크가 Top-k 안에 있는 질문 비율 · MRR: 첫 정답 청크 순위의 역수 평균 · 정답 청크 수: Top-k 중 평균",
        "",
        "## 요약",
        "",
        f"| 검색 구성 | Hit@3 | Hit@{k} | MRR | 정답 청크 수 |",
        "|---|---|---|---|---|",
    ]
    for key, label, _ in VARIANTS:
        m = summary[key]
        bold = "**" if key == "hybrid" else ""
        lines.append(f"| {bold}{label}{bold} | {m['hit_at_3']:.0%} | {m['hit_at_k']:.0%} | {m['mrr']:.3f} | {m['answer_chunks']} |")
    lines += ["", "## 질문별 첫 정답 청크 순위", "", "| 질문 | " + " | ".join(label for _, label, _ in VARIANTS) + " |",
              "|---|" + "---|" * len(VARIANTS)]
    for r in rows:
        cells = []
        for key, _, _ in VARIANTS:
            ranks = r["variants"][key]["hit_ranks"]
            cells.append(f"{ranks[0]}위 ({len(ranks)}개)" if ranks else "없음")
        lines.append(f"| {r['id']} {md_cell(r['album'])}: {md_cell(r['question'], 30)} | " + " | ".join(cells) + " |")
    lines += ["", "## 질문별 검색 결과 (하이브리드 기본값)"]
    for r in rows:
        lines += ["", f"### {r['id']}. {r['album']} — {r['question']}", "",
                  f"영어 검색문: {md_cell(r['rewrite_en'])} · 키워드: {', '.join(r['keywords']) or '-'} · 정답 표현: {', '.join(r['answer_keys'])}",
                  "", "| 순위 | 청크 | 언어 | 정답 |", "|---|---|---|---|"]
        for i, d in enumerate(r["variants"]["hybrid"]["top"], 1):
            title = md_cell(f"{d['title']}" + (f" > {d['section']}" if d["section"] else ""))
            lines.append(f"| {i} | {title} | {d['lang'] or '-'} | {'✅' if d['answer'] else ''} |")
    path = out_path("retrieval_benchmark.md")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    out_path("retrieval_benchmark.json").write_text(json.dumps({"k": k, "summary": summary, "rows": rows}, ensure_ascii=False, indent=2),
                                                    encoding="utf-8")
    print(f"\n저장: {path}")
    for key, label, _ in VARIANTS:
        print(f"   {label:18} {summary[key]}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="검색 벤치마크 (답이 든 청크의 Top-k 포함 여부)")
    ap.add_argument("--k", type=int, default=None, help="Top-k (기본: 설정값)")
    ap.add_argument("--ids", nargs="*", help="retrieval_cases.json 의 질문 ID (기본: 전체)")
    args = ap.parse_args()
    k = args.k or settings()["retrieval"]["top_k"]
    try:
        rows = [run_case(c, k) for c in load_cases(args.ids)]
    except MissingApiKeyError as e:
        print(e.USER_MESSAGE)
        sys.exit(1)
    write_report(rows, k)


if __name__ == "__main__":
    main()
