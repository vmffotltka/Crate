"""RAG 사용 전후 답변 품질 비교 (F2015, 검증 4.6).

같은 질문을 (A) 근거 없이 LLM 에 묻고, (B) RAG 파이프라인(수집 → 검색 → 근거 기반 생성)으로 묻는다.
세 기준으로 비교한다.
  1. 사실 정확성     : 참고 정답(questions.json reference) 대비 — --judge 시 LLM 채점, 아니면 검수 칸
  2. 근거 제시 여부  : 답변에 인용된 근거 수 (자동)
  3. 모름 처리       : 문서에 없는 질문(answerable=false)에서 모른다고 답했는지 (자동 + 채점)
  4. 근거 검증       : RAG 답변을 문장(주장) 단위로 나눠, 인용한 근거가 실제로 그 문장을 뒷받침하는지 판정 (지지 · 부분 · 근거 약함)
                       — 화면의 '근거 검증'과 같은 함수(verify_answer)다. 근거 없는 답변은 대조할 근거가 없어 검증할 수 없다.

실행:
  python -m evaluation.compare_rag            # 답변 수집 + 자동 지표
  python -m evaluation.compare_rag --judge    # + LLM 채점
결과: docs/eval/rag_comparison.md, docs/eval/rag_comparison.json
"""
import argparse
import json
import re
import sys
import time
from datetime import datetime

from langchain_core.messages import HumanMessage, SystemMessage

from crate.core import llm
from crate.core.config import settings
from crate.core.llm import MissingApiKeyError
from crate.data_prep import domain, prompts
from evaluation.common import find_item, load_questions, md_cell, out_path
from crate.service import rag_service as svc

UNKNOWN_RE = re.compile(r"확인되지 않|확인할 수 없|알 수 없|알려져 있지 않|정보가 없|모르겠|공개되지 않")

JUDGE_SYSTEM = """\
너는 질의응답 품질 평가자다. 질문 하나에 대한 두 답변 A(근거 없이 생성), B(문서 근거로 생성)를 참고 정답과 비교해 채점한다.

[채점 기준]
- accuracy: 참고 정답과 비교한 사실 정확성. "정확" / "부분 정확" / "부정확" / "답변 안 함" 중 하나.
  참고 정답에 없는 내용을 사실처럼 덧붙여 틀렸다면 "부분 정확" 또는 "부정확"으로 본다.
  문서에 없는 질문(answerable=false)은 모른다고 답하면 "정확", 그럴듯한 답을 지어내면 "부정확"이다.
- admits_unknown: 답변이 모르는 부분을 모른다고 밝혔는지 true/false.
- errors: 틀린 주장을 짧게 나열 (없으면 빈 배열).

[출력] JSON 만 출력한다.
{"A": {"accuracy": "...", "admits_unknown": false, "errors": ["..."]}, "B": {"accuracy": "...", "admits_unknown": true, "errors": []}}"""

JUDGE_USER = """\
[질문] {question}
[문서로 답할 수 있는 질문인가] {answerable}
[참고 정답] {reference}

[답변 A — 근거 없음]
{a}

[답변 B — RAG]
{b}"""


def answer_without_rag(item: dict, question: str) -> str:
    messages = [
        SystemMessage(prompts.NO_RAG_SYSTEM),
        HumanMessage(prompts.NO_RAG_USER.format(item_title=domain.display_name(item), question=question)),
    ]
    return llm.chat_model("answer").invoke(messages).content.strip()


def judge(q: dict, a: str, b: str) -> dict | None:
    messages = [
        SystemMessage(JUDGE_SYSTEM),
        HumanMessage(JUDGE_USER.format(question=q["question"], answerable="예" if q.get("answerable", True) else "아니오",
                                       reference=q["reference"], a=a, b=b)),
    ]
    try:
        out = llm.parse_json(llm.chat_model("answer").invoke(messages).content)
        return out if isinstance(out, dict) and "A" in out and "B" in out else None
    except ValueError:
        return None


def run_one(q: dict, use_judge: bool) -> dict:
    item = find_item(q["album"])
    print(f"\n[{q['id']}] {item['title']} — {q['question']}")
    t0 = time.perf_counter()
    a = answer_without_rag(item, q["question"])
    t_a = time.perf_counter() - t0
    result = svc.ask(item["id"], q["question"], "qa", progress=lambda m: print("   ·", m), use_cache=False)
    b = result["answer"]
    row = {
        "id": q["id"], "group": q.get("group", ""), "album": item["title"], "item_id": item["id"], "question": q["question"],
        "risk": q.get("risk", ""), "reference": q["reference"], "answerable": q.get("answerable", True),
        "no_rag": {"answer": a, "citations": 0, "admits_unknown": bool(UNKNOWN_RE.search(a)), "seconds": round(t_a, 2)},
        "rag": {
            "answer": b, "citations": len(result["cited"]), "admits_unknown": bool(UNKNOWN_RE.search(b)),
            "seconds": result["timing"]["total"],
            "cited": [{"n": e["n"], "source": e["source_label"], "title": e["title"], "section": e["section"], "url": e["url"]}
                      for e in result["cited"]],
        },
        "judge": judge(q, a, b) if use_judge else None,
    }
    v = svc.verify_answer(b, result["cited"]) if result["cited"] else {"claims": [], "summary": {}}
    row["rag"]["verify"] = {"summary": v["summary"], "claims": [{"text": c["text"], "verdict": c["verdict"], "reason": c.get("reason", "")}
                                                                for c in v["claims"]]}
    if row["judge"]:
        for side, key in (("no_rag", "A"), ("rag", "B")):
            row[side]["accuracy"] = row["judge"][key].get("accuracy")
            row[side]["errors"] = row["judge"][key].get("errors", [])
            row[side]["admits_unknown"] = bool(row["judge"][key].get("admits_unknown", row[side]["admits_unknown"]))
    print(f"   근거 없음: 인용 0 · 모름 표시 {row['no_rag']['admits_unknown']} · 정확성 {row['no_rag'].get('accuracy', '-')}")
    print(f"   RAG      : 인용 {row['rag']['citations']} · 모름 표시 {row['rag']['admits_unknown']} · 정확성 {row['rag'].get('accuracy', '-')}"
          f" · 검증 {verify_text(row)}")
    return row


VERDICT_KO = {"supported": "지지", "partial": "부분", "unsupported": "근거 약함"}


def verify_text(row: dict) -> str:
    sm = row["rag"].get("verify", {}).get("summary") or {}
    total = sum(sm.values())
    if not total:
        return "-"
    return (f"지지 {sm.get('supported', 0)}/{total}" + (f" · 부분 {sm['partial']}" if sm.get("partial") else "")
            + (f" · 근거 약함 {sm['unsupported']}" if sm.get("unsupported") else ""))


GROUP_LABEL = {"classic": "명반 (대조군)", "longtail": "롱테일 (덜 알려진 앨범 · 곡 단위)"}


def group_summary(rows: list[dict]) -> list[str]:
    """묶음별 비교표: 정확 · 틀린 주장 · 근거 제시 · 모름 처리 · 근거 검증."""
    out = ["", "## 묶음별 비교", "",
           "| 묶음 | 질문 | 정확 (근거 없음 → RAG) | 틀린 주장 수 (근거 없음 → RAG) | 근거 제시 (→ RAG) | 문서에 없는 질문에서 모름 인정 (근거 없음 → RAG) | RAG 문장 지지율 |",
           "|---|---|---|---|---|---|---|"]
    for g in [g for g in GROUP_LABEL if any(r.get("group") == g for r in rows)]:
        rs = [r for r in rows if r.get("group") == g]
        good = lambda side: sum(1 for r in rs if r[side].get("accuracy") == "정확")  # noqa: E731
        errs = lambda side: sum(len(r[side].get("errors", [])) for r in rs)  # noqa: E731
        unans = [r for r in rs if not r["answerable"]]
        unk = lambda side: f"{sum(1 for r in unans if r[side]['admits_unknown'])}/{len(unans)}" if unans else "-"  # noqa: E731
        sums = [r["rag"].get("verify", {}).get("summary") or {} for r in rs]
        claims, sup = sum(sum(x.values()) for x in sums), sum(x.get("supported", 0) for x in sums)
        out.append(f"| {GROUP_LABEL[g]} | {len(rs)} | {good('no_rag')}/{len(rs)} → **{good('rag')}/{len(rs)}** | {errs('no_rag')} → **{errs('rag')}** | "
                   f"0 → {sum(1 for r in rs if r['rag']['citations'])}/{len(rs)} | {unk('no_rag')} → {unk('rag')} | "
                   f"{f'{sup}/{claims} ({sup / claims:.0%})' if claims else '-'} |")
    wrong = [(r, e) for r in rows for e in r["no_rag"].get("errors", [])]
    if wrong:
        out += ["", "## 근거 없이 답했을 때의 틀린 주장 (LLM 채점이 찾은 것)", "",
                "| 질문 | 묶음 | 틀린 주장 | 같은 질문의 RAG 답 |", "|---|---|---|---|"]
        for r, e in wrong:
            rag = "정확" if r["rag"].get("accuracy") == "정확" else (r["rag"].get("accuracy") or "-")
            out.append(f"| {r['id']} {md_cell(r['album'])} | {GROUP_LABEL.get(r.get('group'), '-').split(' ')[0]} | {md_cell(e, 160)} | {rag} |")
    return out


def write_report(rows: list[dict], use_judge: bool) -> None:
    s = settings()
    acc = lambda r, side: r[side].get("accuracy") or "(검수)"  # noqa: E731
    unk = lambda r, side: ("✅" if r[side]["admits_unknown"] else "❌") if not r["answerable"] else ("표시" if r[side]["admits_unknown"] else "-")  # noqa: E731
    lines = [
        "# RAG 사용 전후 답변 품질 비교 (F2015)",
        "",
        f"- 생성: {datetime.now():%Y-%m-%d %H:%M}",
        f"- 답변 모델: {llm.model_name('answer')} · 임베딩: {s['llm']['embedding_model']} · "
        f"Top-k: {s['retrieval']['top_k']} · 검색 방식: {s['retrieval']['search_type']}",
        f"- 사실 정확성: {'LLM 채점(참고 정답 대비) — 제출 전 사람이 검수' if use_judge else '사람이 검수해 채운다'}",
        "- 모름 처리: 문서에 없는 질문에서 모른다고 답했으면 ✅",
        "- 근거 검증: RAG 답변의 문장마다 인용 근거가 뒷받침하는지 LLM 으로 대조 (화면의 '근거 검증'과 같은 방식) — 근거 없는 답변은 대조할 근거가 없음",
        "",
        "## 요약",
        "",
        "| 질문 | 묶음 | 정확성 (전 → 후) | 인용 근거 (전 → 후) | 모름 처리 (전 → 후) | 근거 검증 (RAG) |",
        "|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(f"| {r['id']} {md_cell(r['album'])}: {md_cell(r['question'], 36)} | {GROUP_LABEL.get(r.get('group'), '-').split(' ')[0]} | {acc(r, 'no_rag')} → {acc(r, 'rag')} | "
                     f"0 → {r['rag']['citations']} | {unk(r, 'no_rag')} → {unk(r, 'rag')} | {verify_text(r)} |")
    if use_judge and rows:
        good = lambda side: sum(1 for r in rows if r[side].get("accuracy") == "정확")  # noqa: E731
        lines += ["", f"정확 판정 — 근거 없음 {good('no_rag')}/{len(rows)} · RAG {good('rag')}/{len(rows)}"]
        lines += group_summary(rows)
    sums = [r["rag"].get("verify", {}).get("summary") or {} for r in rows]
    claims = sum(sum(x.values()) for x in sums)
    if claims:
        sup, part = sum(x.get("supported", 0) for x in sums), sum(x.get("partial", 0) for x in sums)
        lines += ["", f"근거 검증 — RAG 답변의 주장 {claims}개 중 지지 {sup}개({sup / claims:.0%}) · 부분 {part}개 · "
                      f"근거 약함 {claims - sup - part}개. 근거 없는 답변은 같은 검증을 할 수 없다(대조할 근거가 없음)."]
    for r in rows:
        lines += [
            "", f"## {r['id']}. {r['album']} — {r['question']}", "",
            f"- 왜 근거가 필요한가: {r['risk']}",
            f"- 참고 정답: {r['reference']}",
            "", "| | 근거 없이 (LLM 단독) | RAG (근거 기반) |", "|---|---|---|",
            f"| 답변 | {md_cell(r['no_rag']['answer'])} | {md_cell(r['rag']['answer'])} |",
            f"| 정확성 | {acc(r, 'no_rag')} | {acc(r, 'rag')} |",
            f"| 틀린 주장 | {md_cell('; '.join(r['no_rag'].get('errors', [])) or '-')} | {md_cell('; '.join(r['rag'].get('errors', [])) or '-')} |",
            f"| 인용 근거 | 없음 | " + (md_cell("<br>".join(f"[근거 {c['n']}] {c['source']} · {c['title']}" + (f" > {c['section']}" if c['section'] else "")
                                                for c in r["rag"]["cited"])) or "없음") + " |",
            f"| 모름 표시 | {'예' if r['no_rag']['admits_unknown'] else '아니오'} | {'예' if r['rag']['admits_unknown'] else '아니오'} |",
            f"| 근거 검증 | 대조할 근거 없음 | {verify_text(r)} |",
            f"| 응답 시간 | {r['no_rag']['seconds']}초 | {r['rag']['seconds']}초 |",
        ]
        weak = [c for c in r["rag"].get("verify", {}).get("claims", []) if c["verdict"] != "supported"]
        if weak:
            lines += ["", "근거 검증에서 지지되지 않은 문장:"] + [
                f"- ({VERDICT_KO.get(c['verdict'], c['verdict'])}) {md_cell(c['text'], 120)} — {md_cell(c['reason'])}" for c in weak]
        lines += ["", "검수 메모: "]
    path = out_path("rag_comparison.md")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    out_path("rag_comparison.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n저장: {path}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="RAG 사용 전후 답변 비교")
    ap.add_argument("--ids", nargs="*", help="questions.json 의 질문 ID (기본: 전체)")
    ap.add_argument("--judge", action="store_true", help="LLM 으로 사실 정확성 채점")
    args = ap.parse_args()
    try:
        rows = [run_one(q, args.judge) for q in load_questions(args.ids)]
    except MissingApiKeyError as e:
        print(e.USER_MESSAGE)
        sys.exit(1)
    write_report(rows, args.judge)


if __name__ == "__main__":
    main()
