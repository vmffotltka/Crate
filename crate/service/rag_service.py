"""서비스 계층: Streamlit 화면과 FastAPI 서버가 공통으로 쓰는 기능.

- system_status / blocking_issue : 색인 없음 · 키 누락 등 상태 점검 (F2012)
- ask      : 문서 수집(F2003~F2005) → LangGraph retrieve/generate(F2006~F2008)
             mode = qa(질의응답, F2009) / guide(청취 가이드) / factcheck(사실 판정) (F2010)
- explore  : 자연어 조건으로 앨범 탐색 (F2011)
- user_message : 예외를 화면용 안내 문구로 바꾼다. 키 · 프롬프트 · 추적 정보는 노출하지 않는다 (NF2004).
"""
import logging
import re
import time
from typing import Callable

from langchain_core.messages import HumanMessage, SystemMessage

from crate.collect import pipeline
from crate.core import llm
from crate.core.config import secrets, settings
from crate.data_prep import domain, prompts
from crate.rag import graph, retrieve
from crate.service import answer_cache
from crate.vectorstore import store

log = logging.getLogger("hiphoplab")

MODES = {"qa": "질의응답", "guide": "청취 가이드", "factcheck": "사실 판정"}
VERDICTS = ("일부 사실", "확인 불가", "사실", "거짓")
VERDICT_RE = re.compile(r"^\s*\**\s*판정\s*[:：]\s*\**\s*(일부 사실|확인 불가|사실|거짓)\s*\**\s*$", re.M)

Progress = Callable[[str], None]


def _noop(_msg: str) -> None:
    pass


# ------------------------------------------------------------------ 상태
def system_status() -> dict:
    from crate.vectorstore import store

    items = domain.load_items()
    db_ok = store.healthy()
    return {
        "db_ok": db_ok,
        "items": len(items),
        "meta_indexed": store.count("meta"),
        "doc_chunks": store.count("docs"),
        "has_api_key": secrets().has_api_key,
        "disclaimer": domain.DISCLAIMER,
    }


def blocking_issue(status: dict) -> dict | None:
    """질문을 받을 수 없는 상태면 {kind, message, command} 를 돌려준다."""
    if status["items"] == 0:
        return {"kind": "no_items", "message": f"{domain.ITEM_NOUN} 데이터가 없습니다. 먼저 수집 스크립트를 실행하세요.",
                "command": "python -m crate.data_prep.collect_albums"}
    if not status["has_api_key"]:
        return {"kind": "no_key", "message": llm.MissingApiKeyError.USER_MESSAGE, "command": None}
    if not status.get("db_ok", True):
        return {"kind": "no_db", "message": "벡터 DB 서버에 연결하지 못했습니다. 서버를 먼저 실행하세요.",
                "command": "chroma run --path chroma_db --port 8001"}
    if status["meta_indexed"] == 0:
        return {"kind": "no_index", "message": f"{domain.ITEM_NOUN} 메타데이터 색인이 비어 있습니다. 색인 스크립트를 실행하세요.",
                "command": "python -m crate.vectorstore.index_meta"}
    return None


# ------------------------------------------------------------------ 질의
def split_verdict(answer: str) -> tuple[str | None, str]:
    """사실 판정 답변에서 '판정: X' 줄을 떼어 (판정, 나머지 본문) 으로."""
    m = VERDICT_RE.search(answer)
    if not m:
        return None, answer
    return m.group(1), (answer[: m.start()] + answer[m.end():]).strip()


def _cache_scopes(item_id: str, mode: str, compare_with: str | None) -> list[str]:
    if mode == "person":
        return [domain.ENTITY_PREFIX + item_id.removeprefix(domain.ENTITY_PREFIX)]
    if mode == "sample":
        return [domain.SAMPLE_PREFIX + item_id.removeprefix(domain.SAMPLE_PREFIX)]
    return [item_id] + ([compare_with] if mode == "compare" and compare_with else [])


def _replay(hit: dict, t0: float, progress: Progress, on_token, on_evidence) -> dict:
    """저장된 답변을 새로 만든 것처럼 흘려보낸다 (화면은 스트리밍 · 근거 이벤트를 그대로 받는다)."""
    progress("같은 질문에 대한 저장된 답변을 불러왔습니다")
    if on_evidence:
        on_evidence(hit["evidence"])
    if on_token:
        answer = (f"판정: {hit['verdict']}\n\n" if hit.get("verdict") else "") + hit["answer"]
        for i in range(0, len(answer), 40):
            on_token(answer[i:i + 40])
    c = dict(hit["collect"], indexed=[], candidates=[], selected=[], discarded=[],
             notes=["같은 질문 · 같은 설정 · 같은 문서라서 저장된 답변과 근거를 다시 썼습니다(LLM 호출 없음). "
                    "문서가 새로 수집되면 다시 생성합니다."])
    return {**hit, "collect": c, "cached": True,
            "collected_docs": len(pipeline.collected_documents(hit["item_id"])),
            "timing": {"collect": 0.0, "total": round(time.perf_counter() - t0, 2)}}


def ask(item_id: str, question: str, mode: str = "qa", progress: Progress | None = None,
        top_k: int | None = None, search_type: str | None = None,
        on_token: Callable[[str], None] | None = None,
        on_evidence: Callable[[list[dict]], None] | None = None,
        history: list[dict] | None = None, compare_with: str | None = None, use_cache: bool = True) -> dict:
    """on_token 을 주면 답변을 생성되는 대로 흘려보낸다(스트리밍). 반환값은 스트리밍 여부와 같다.
    history(같은 앨범의 이전 대화, [{"role", "text"}])를 주면 프롬프트 1 이 지시어를 풀어 완결된 질문으로 바꾸고,
    검색 · 수집 · 답변은 그 질문으로 한다. 이전 대화 자체는 답변 프롬프트에 넣지 않는다(근거 밖 내용 차단).
    이전 대화 없이 같은 질문을 다시 하면 저장된 답변을 돌려준다(answer_cache). use_cache=False 면 항상 새로 만든다."""
    progress = progress or _noop
    t0 = time.perf_counter()
    cacheable = use_cache and not history and answer_cache.enabled()
    scopes = _cache_scopes(item_id, mode, compare_with)
    if cacheable:
        hit = answer_cache.get(answer_cache.key(scopes, mode, question, compare_with, top_k, search_type))
        if hit:
            return _replay(hit, t0, progress, on_token, on_evidence)
    result = _ask(item_id, question, mode, progress, top_k, search_type, on_token, on_evidence, history, compare_with, t0)
    result["cached"] = False
    if cacheable and result["answer"].strip():
        answer_cache.put(answer_cache.key(scopes, mode, question, compare_with, top_k, search_type), result)
    return result


def _ask(item_id: str, question: str, mode: str, progress: Progress, top_k: int | None, search_type: str | None,
         on_token, on_evidence, history: list[dict] | None, compare_with: str | None, t0: float) -> dict:
    if mode == "person":
        return ask_person(item_id, question, progress, top_k, search_type, on_token, on_evidence, history)
    if mode == "sample":
        return ask_sample(item_id, question, progress, top_k, search_type, on_token, on_evidence, history)
    item = domain.items_by_id()[item_id]

    if mode == "guide":
        question = question.strip() or prompts.GUIDE_DEFAULT_REQUEST
    other = None
    if mode == "compare":   # 두 앨범 비교: 두 번째 앨범도 자체 문서는 항상 확보한다
        other = domain.items_by_id().get(compare_with or "")
        if other is None or other["id"] == item_id:
            raise ValueError("비교할 다른 앨범을 골라 주세요.")
        question = question.strip() or prompts.COMPARE_DEFAULT_REQUEST
        pipeline.ensure_own_documents(other, pipeline.CollectReport(item_id=other["id"]), pipeline.WikipediaSource(), progress)
        pipeline.collect_log().save()

    collect_q = f"{domain.display_name(other)} 과 비교: {question}" if other else question
    report = pipeline.collect_for_question(item, collect_q, progress, history=history, external=other is None)
    t_collect = time.perf_counter() - t0
    # 이전 대화가 있을 때만 다시 쓴 질문을 쓴다 (없으면 "이 앨범" → 제목 치환 정도라 원래 질문이 낫다)
    resolved = (report.standalone or question) if history else question
    if resolved != question:
        progress(f"이전 대화를 반영한 질문: {resolved}")
    search_query = f"{item['title']} {resolved} {prompts.GUIDE_SEARCH_QUERY}" if mode == "guide" else ""

    progress("근거 검색 · 답변 생성 중")
    state = graph.run(item_id, resolved, mode=mode, search_query=search_query, top_k=top_k, search_type=search_type,
                      extra_queries=[report.rewrite_en] if report.rewrite_en else [], keywords=report.keywords,
                      compare_with=other["id"] if other else None,
                      on_token=on_token, on_evidence=on_evidence)

    verdict, body = split_verdict(state["answer"]) if mode == "factcheck" else (None, state["answer"])
    return {
        "item_id": item_id,
        "mode": mode,
        "question": question,
        "answer": body,
        "verdict": verdict,
        "cited": state["cited"],
        "evidence": state["evidence"],
        "no_citation": state["no_citation"],
        "collect": report.to_dict(),
        "collected_docs": len(pipeline.collected_documents(item_id)),
        "timing": {"collect": round(t_collect, 2), "total": round(time.perf_counter() - t0, 2)},
        "retrieval": {
            "top_k": top_k or settings()["retrieval"]["top_k"],
            "search_type": search_type or settings()["retrieval"]["search_type"],
            "rewrite_en": report.rewrite_en,
            "standalone": resolved if resolved != question else "",
            "compare_with": other["id"] if other else None,
        },
    }


def ask_person(person_id: str, question: str, progress: Progress, top_k: int | None, search_type: str | None,
               on_token, on_evidence, history: list[dict] | None) -> dict:
    """아티스트 · 프로듀서 질문 (person_id = "E:<QID>" 또는 QID). 새 문서는 수집하지 않는다 —
    인물 위키 문서와 참여 앨범 문서는 이미 색인되어 있다. 프롬프트 1 은 영어 검색문 · 어휘 검색어 · 지시어 풀이에만 쓴다."""
    from crate.service import people

    t0 = time.perf_counter()
    qid = person_id.removeprefix(domain.ENTITY_PREFIX)
    subject = people.pseudo_item(qid)
    if subject is None:
        raise ValueError("인물을 찾을 수 없습니다.")
    progress("검색어 추출 중 (프롬프트 1)")
    report = pipeline.CollectReport(item_id=subject["id"])
    try:
        plan = pipeline.extract_queries(subject, question, history)
        report.queries, report.rewrite_en, report.standalone, report.keywords = (
            plan.queries, plan.rewrite_en, plan.standalone, plan.keywords)
    except ValueError:
        report.notes.append("검색어 추출 결과를 해석하지 못해 질문 그대로 검색합니다.")
    report.notes.append("인물 질문은 그 인물의 위키 문서와 참여 앨범 문서를 근거로 씁니다(새로 수집하지 않음).")
    resolved = (report.standalone or question) if history else question
    if resolved != question:
        progress(f"이전 대화를 반영한 질문: {resolved}")
    progress("근거 검색 · 답변 생성 중")
    state = graph.run(subject["id"], resolved, mode="person", top_k=top_k, search_type=search_type,
                      extra_queries=[report.rewrite_en] if report.rewrite_en else [], keywords=report.keywords,
                      subject_title=f"{subject['title']}" + (f" ({subject['artists_ko'][0]})" if subject["artists_ko"] else ""),
                      on_token=on_token, on_evidence=on_evidence)
    return {
        "item_id": subject["id"], "mode": "person", "question": question, "answer": state["answer"], "verdict": None,
        "cited": state["cited"], "evidence": state["evidence"], "no_citation": state["no_citation"],
        "collect": report.to_dict(),
        "collected_docs": len(pipeline.collected_documents(subject["id"])),
        "timing": {"collect": 0.0, "total": round(time.perf_counter() - t0, 2)},
        "retrieval": {
            "top_k": top_k or settings()["retrieval"]["top_k"],
            "search_type": search_type or settings()["retrieval"]["search_type"],
            "rewrite_en": report.rewrite_en, "standalone": resolved if resolved != question else "", "compare_with": None,
        },
    }


def ask_sample(key: str, question: str, progress: Progress, top_k: int | None, search_type: str | None,
               on_token, on_evidence, history: list[dict] | None = None) -> dict:
    """샘플 원곡 질문 (item_id = 원곡 키 '아티스트 – 제목', 앞에 "S:" 가 붙어도 된다).
    근거: 원곡 문서(S: 범위) + 그 원곡을 쓴 곡이 실린 앨범들의 수록곡 · 곡 · 앨범 문서. 새로 수집하지 않는다.
    프롬프트 1 은 이전 대화의 지시어 풀이 · 영어 검색문 · 어휘 검색어에만 쓴다."""
    from crate.service import samples

    t0 = time.perf_counter()
    key = key.removeprefix(domain.SAMPLE_PREFIX)
    o = samples.original(key)
    if o is None:
        raise ValueError("샘플 원곡을 찾을 수 없습니다.")
    question = question.strip() or f"{o['artist']}의 “{o['title']}”을 샘플링한 곡들은 이 샘플을 각각 어떻게 썼어?"
    subject = {"id": f"{domain.SAMPLE_PREFIX}{key}", "title": o["title"], "artists": [o["artist"]], "artists_ko": [],
               "release_date": "미상", "genres": [], "producers": []}
    report = pipeline.CollectReport(item_id=subject["id"])
    progress("검색어 추출 중 (프롬프트 1)")
    try:
        plan = pipeline.extract_queries(subject, question, history)
        report.queries, report.rewrite_en, report.standalone, report.keywords = (
            plan.queries, plan.rewrite_en, plan.standalone, plan.keywords)
    except ValueError:
        report.notes.append("검색어 추출 결과를 해석하지 못해 질문 그대로 검색합니다.")
    report.notes.append("샘플 원곡 질문은 원곡 문서와, 그 원곡을 쓴 곡이 실린 앨범들의 문서를 근거로 씁니다(새로 수집하지 않음).")
    resolved = (report.standalone or question) if history else question
    if resolved != question:
        progress(f"이전 대화를 반영한 질문: {resolved}")
    uses = "\n".join(f"- {u['track']} ({samples_album_label(u['item_id'])})"
                     + (f" · 프로듀서 {', '.join(u['producers'])}" if u.get("producers") else "") for u in o["uses"][:16])
    progress("근거 검색 · 답변 생성 중")
    state = graph.run(key, f"{resolved}\n\n[이 원곡을 쓴 크레이트 속 곡 (MusicBrainz)]\n{uses}", mode="sample",
                      search_query=resolved, top_k=top_k, search_type=search_type,
                      extra_queries=[report.rewrite_en] if report.rewrite_en else [], keywords=report.keywords,
                      subject_title=f"{o['artist']} – {o['title']} (크레이트에서 {o['albums']}장이 샘플링)",
                      on_token=on_token, on_evidence=on_evidence)
    return {
        "item_id": subject["id"], "mode": "sample", "question": question, "answer": state["answer"], "verdict": None,
        "cited": state["cited"], "evidence": state["evidence"], "no_citation": state["no_citation"],
        "collect": report.to_dict(), "collected_docs": 0,
        "timing": {"collect": 0.0, "total": round(time.perf_counter() - t0, 2)},
        "retrieval": {"top_k": top_k or settings()["retrieval"]["top_k"],
                      "search_type": search_type or settings()["retrieval"]["search_type"],
                      "rewrite_en": report.rewrite_en, "standalone": resolved if resolved != question else "",
                      "compare_with": None},
    }


def samples_album_label(item_id: str) -> str:
    it = domain.items_by_id().get(item_id)
    return f"{it['title']} — {', '.join(it['artists'])}, {it.get('year') or '?'}" if it else item_id


# ------------------------------------------------------------------ 이어서 물어보기
def subject_title(item_id: str) -> str | None:
    """대화 상대 이름: 앨범 "제목 — 아티스트", 인물 "E:<QID>", 샘플 원곡 "S:<원곡 키>". 없으면 None."""
    if item_id.startswith(domain.ENTITY_PREFIX):
        p = domain.people_index().get(item_id.removeprefix(domain.ENTITY_PREFIX))
        return f"{p['name']} (아티스트 · 프로듀서)" if p else None
    if item_id.startswith(domain.SAMPLE_PREFIX):
        from crate.service import samples

        o = samples.original(item_id.removeprefix(domain.SAMPLE_PREFIX))
        return f"{o['artist']} – {o['title']} (샘플 원곡)" if o else None
    item = domain.items_by_id().get(item_id)
    return domain.display_name(item) if item else None


def followups(item_id: str, question: str, answer: str, evidence_titles: list[str], limit: int = 3) -> list[str]:
    """답변 아래에 띄울 후속 질문. 답변 · 근거 제목에 나온 대상만 다룬다. 실패하면 빈 목록(화면은 칩 없이 둔다)."""
    title = subject_title(item_id)
    if not title or not answer.strip():
        return []
    messages = [
        SystemMessage(prompts.FOLLOWUP_SYSTEM),
        HumanMessage(prompts.FOLLOWUP_USER.format(
            item_title=title, question=question.strip()[:300],
            answer=pipeline.CITE_MARK.sub("", answer)[:1800],
            evidence="\n".join(f"- {t}" for t in evidence_titles[:10]) or "(없음)",
        )),
    ]
    try:
        raw = llm.parse_json(llm.chat_model("query").invoke(messages).content)
    except Exception:  # 후속 질문은 부가 기능이라 실패해도 답변에는 영향이 없게 한다
        log.exception("후속 질문 생성 실패")
        return []
    out = []
    for q in raw if isinstance(raw, list) else []:
        q = str(q).strip()
        if 4 <= len(q) <= 80 and q != question.strip() and q not in out:
            out.append(q)
    return out[:limit]


# ------------------------------------------------------------------ 근거 검증
VERDICTS = ("supported", "partial", "unsupported")
# 문장 경계: 마침표 또는 근거 표기 뒤의 공백. 단, 바로 뒤에 근거 표기가 이어지면 아직 같은 문장이다.
#   "…만들었습니다.[근거 2][근거 3] 피아노…" → 근거 뒤에서 나눔 / "…입니다. [근거 4]" → 나누지 않음
#   마침표는 앞 글자가 한글 · 닫는 괄호 · 따옴표일 때만 문장 끝으로 본다 ("Eric B. & Rakim", "Dr. Dre" 에서 자르지 않도록)
SENTENCE_END = re.compile(r"(?<=[가-힣)\"”’]\.)(?!\s*\[근거)\s+|(?<=[!?])(?!\s*\[근거)\s+|(?<=\])\s+(?!\[근거)")


def answer_claims(answer: str, limit: int = 14) -> list[dict]:
    """답변 → 근거 번호가 붙은 문장 목록 [{"text", "cited": [N]}]. 표 · 목록도 줄 단위로 나눠 본다."""
    out = []
    pieces = [p for line in answer.splitlines() for p in SENTENCE_END.split(line)]
    for raw in pieces:
        sentence = raw.strip().lstrip("-*#>| ").strip()
        nums = []
        for m in pipeline.CITE_MARK.finditer(sentence):
            nums += [int(x) for x in re.findall(r"\d+", m.group(0)) if int(x) not in nums]
        text = pipeline.CITE_MARK.sub("", sentence).strip(" |")
        if nums and len(text) >= 8:
            out.append({"text": text[:400], "cited": nums})
    return out[:limit]


def verify_answer(answer: str, evidence: list[dict]) -> dict:
    """답변의 근거 번호가 붙은 문장마다, 인용한 근거 원문이 그 문장을 뒷받침하는지 LLM 으로 판정한다.
    evidence: [{"n", "title", "content"}] (답변이 인용한 근거). 실패하면 claims 가 빈 목록."""
    by_n = {int(e["n"]): e for e in evidence}
    claims = [c for c in answer_claims(answer) if any(n in by_n for n in c["cited"])]
    if not claims:
        return {"claims": [], "summary": {v: 0 for v in VERDICTS}}
    blocks = []
    for i, c in enumerate(claims, 1):
        refs = "\n".join(f"  [근거 {n}] {by_n[n]['title']}: {str(by_n[n]['content'])[:900]}" for n in c["cited"] if n in by_n)
        blocks.append(f"{i}. 문장: {c['text']}\n{refs}")
    messages = [SystemMessage(prompts.VERIFY_SYSTEM), HumanMessage(prompts.VERIFY_USER.format(claims="\n\n".join(blocks)))]
    try:
        raw = llm.parse_json(llm.chat_model("verify").invoke(messages).content)
    except Exception:
        log.exception("근거 검증 실패")
        return {"claims": [], "summary": {v: 0 for v in VERDICTS}}
    judged = {int(x["id"]): x for x in raw if isinstance(x, dict) and str(x.get("id", "")).isdigit()} if isinstance(raw, list) else {}
    for i, c in enumerate(claims, 1):
        j = judged.get(i, {})
        c["verdict"] = j.get("verdict") if j.get("verdict") in VERDICTS else "partial"
        c["reason"] = str(j.get("reason", "판정 결과를 받지 못했습니다."))[:300]
    summary = {v: sum(1 for c in claims if c["verdict"] == v) for v in VERDICTS}
    return {"claims": claims, "summary": summary}


# ------------------------------------------------------------------ 조건 탐색
def parse_condition(condition: str) -> dict:
    """자연어 조건 → {year_from, year_to, genres, artists, producers, labels}. 실패하면 빈 dict."""
    messages = [SystemMessage(prompts.EXPLORE_PARSE_SYSTEM), HumanMessage(condition)]
    try:
        out = llm.parse_json(llm.chat_model("select").invoke(messages).content)
    except ValueError:
        return {}
    return out if isinstance(out, dict) else {}


def _has(values: list[str], wanted: str) -> bool:
    w = wanted.strip().lower()
    return bool(w) and any(w in v.lower() or v.lower() in w for v in values if v)


GENERIC_GENRES = {"hip-hop", "hip hop", "hip-hop music", "hip hop music", "rap", "힙합", "힙합 음악", "랩"}


def clean_condition(cond: dict) -> dict:
    """모든 앨범에 해당하는 전체 장르('hip-hop' 등)는 필터로 쓸모가 없으니 뺀다."""
    cond = dict(cond)
    cond["genres"] = [g for g in cond.get("genres") or [] if g.strip().lower() not in GENERIC_GENRES]
    cond["keywords"] = [k for k in cond.get("keywords") or [] if isinstance(k, str) and k.strip()]
    return cond


def keyword_doc_text(keywords: list[str]) -> dict[str, str]:
    """키워드가 든 '앨범 자체 문서'(위키 본문 · MusicBrainz) 청크를 앨범별로 모은다. Chroma 전문 검색이라 임베딩이 필요 없다.
    수상 · 차트 같은 사실은 짧은 소개문에 없고 본문(Accolades 등)에만 있는 경우가 많아서다."""
    keys = [k for k in keywords if k.strip()]
    col = store.raw_collection("docs")
    if col is None or not keys:
        return {}
    where_doc = {"$contains": keys[0]} if len(keys) == 1 else {"$or": [{"$contains": k} for k in keys]}
    res = col.get(where={"own": True}, where_document=where_doc, include=["documents", "metadatas"])
    out: dict[str, str] = {}
    for doc, meta in zip(res["documents"], res["metadatas"]):
        item_id = (meta or {}).get("item_id", "")
        if item_id and not item_id.startswith(domain.ENTITY_PREFIX):
            out[item_id] = f"{out.get(item_id, '')}\n{doc}"
    return out


def structured_candidates(cond: dict, items: list[dict], limit: int, doc_text: dict[str, str] | None = None) -> list[dict]:
    """구조화한 조건으로 메타데이터를 직접 거른다. 칸끼리는 모두(AND) 만족, 키워드는 같은 뜻의 표현이라 하나만(OR) 맞아도 된다.
    키워드는 수상 내역 · 소개문(한 · 영) · 앨범 자체 문서 본문(doc_text)에서 찾는다. 인지도(sitelinks) 순으로."""
    doc_text = doc_text or {}

    def ok(it: dict) -> bool:
        year = it.get("year") or 0
        if cond.get("year_from") and year < int(cond["year_from"]):
            return False
        if cond.get("year_to") and year > int(cond["year_to"]):
            return False
        genres = (it.get("genres") or []) + (it.get("genres_ko") or [])
        if any(not _has(genres, g) for g in cond.get("genres") or []):
            return False
        if cond.get("keywords"):
            text = (" ".join(it.get("awards", [])) + " " + domain.item_summaries(it) + " " + doc_text.get(it["id"], "")).lower()
            if not any(k.lower() in text for k in cond["keywords"]):
                return False
        for field, values in (("artists", it["artists"] + it.get("artists_ko", [])),
                              ("producers", it.get("producers", [])), ("labels", it.get("labels", []))):
            wanted = cond.get(field) or []
            if wanted and not any(_has(values, w) for w in wanted):
                return False
        return True

    if not any(cond.get(k) for k in ("year_from", "year_to", "genres", "artists", "producers", "labels", "keywords")):
        return []
    return sorted((it for it in items if ok(it)), key=lambda it: -it["sitelinks"])[:limit]


def explore(condition: str, progress: Progress | None = None) -> dict:
    """하이브리드 후보 검색 → LLM 검증.
    1) 조건을 구조화해 메타데이터를 직접 거르고 2) 메타데이터 색인 유사도 검색 후보를 더한 뒤
    3) LLM 이 조건을 모두 만족하는 항목만 고른다."""
    progress = progress or _noop
    cfg = settings()["retrieval"]
    t0 = time.perf_counter()

    progress("조건 구조화 중 (연도 · 장르 · 아티스트 · 프로듀서)")
    by_id = domain.items_by_id()
    cond = clean_condition(parse_condition(condition))
    doc_text = keyword_doc_text(cond.get("keywords") or [])
    hits = structured_candidates(cond, list(by_id.values()), cfg["explore_candidates"] * 2, doc_text)
    progress(f"메타데이터 필터 {len(hits)}건 · 유사도 검색으로 후보 보강")
    similar = [by_id[m["item_id"]] for m in retrieve.search_items(condition, cfg["explore_candidates"]) if m.get("item_id") in by_id]
    candidates = list({it["id"]: it for it in hits + similar}.values())[: cfg["explore_candidates"] * 2]
    if not candidates:
        return {"condition": condition, "candidates": 0, "picks": [], "elapsed": round(time.perf_counter() - t0, 2)}

    progress(f"후보 {len(candidates)}건 중 조건에 맞는 {domain.ITEM_NOUN} 선별")
    messages = [
        SystemMessage(prompts.EXPLORE_SYSTEM.format(max_pick=cfg["explore_max_pick"])),
        HumanMessage(prompts.EXPLORE_USER.format(
            condition=condition,
            candidates="\n".join(domain.explore_line(it, cond.get("keywords"), extra_text=doc_text.get(it["id"], "")) for it in candidates),
        )),
    ]
    try:
        raw = llm.parse_json(llm.chat_model("verify").invoke(messages).content)
    except ValueError:
        raw = []
    allowed = {it["id"] for it in candidates}
    picks, seen = [], set()
    for x in raw if isinstance(raw, list) else []:
        if isinstance(x, dict) and x.get("id") in allowed and x["id"] not in seen:  # 후보에 없는 ID 는 버린다
            seen.add(x["id"])
            picks.append({"item_id": x["id"], "reason": str(x.get("reason", ""))})
    return {
        "condition": condition,
        "candidates": len(candidates),
        "picks": picks[: cfg["explore_max_pick"]],
        "elapsed": round(time.perf_counter() - t0, 2),
        "parsed": cond,
        "filter_hits": len(hits),
    }


# ------------------------------------------------------------------ 오류 안내
def is_transient(exc: Exception) -> bool:
    """잠깐 기다렸다 다시 하면 될 가능성이 큰 오류 (연결 · 시간 초과 · 요청 제한 · 게이트웨이 5xx)."""
    import openai
    import requests

    if isinstance(exc, (openai.APIConnectionError, openai.APITimeoutError, openai.RateLimitError, openai.InternalServerError)):
        return True
    if isinstance(exc, (requests.ConnectionError, requests.Timeout)):
        return True
    status = getattr(getattr(exc, "response", None), "status_code", None) or getattr(exc, "status_code", None)
    return isinstance(status, int) and status in (502, 503, 504)


def user_message(exc: Exception) -> str:
    """예외 → 화면용 안내. 상세 내용은 서버 로그에만 남긴다 (NF2004)."""
    import openai
    import requests

    log.exception("요청 처리 실패")
    if isinstance(exc, llm.MissingApiKeyError):
        return exc.USER_MESSAGE
    if isinstance(exc, openai.AuthenticationError):
        return "API 키가 올바르지 않습니다. .env 의 OPENAI_API_KEY 를 확인해 주세요."
    if isinstance(exc, openai.NotFoundError):
        return "설정된 모델을 찾을 수 없습니다. config/settings.json 의 모델 이름을 확인해 주세요."
    if isinstance(exc, openai.RateLimitError):
        return "요청이 많아 잠시 제한되었습니다. 잠시 후 다시 시도해 주세요."
    if isinstance(exc, (openai.APIConnectionError, openai.APITimeoutError)):
        return "LLM 서버에 연결하지 못했습니다. 잠시 후 다시 시도해 주세요. 계속되면 네트워크와 OPENAI_BASE_URL 설정을 확인해 주세요."
    if isinstance(exc, openai.InternalServerError):
        return "LLM 서버가 잠시 응답하지 않습니다. 잠시 후 다시 시도해 주세요."
    if isinstance(exc, openai.BadRequestError):
        return "모델이 요청을 거부했습니다. 모델 이름과 설정(temperature 등)을 확인해 주세요."
    if isinstance(exc, requests.RequestException):
        return "위키백과에 연결하지 못했습니다. 네트워크 상태를 확인한 뒤 다시 시도해 주세요."
    return "요청을 처리하는 중 문제가 발생했습니다. 잠시 후 다시 시도해 주세요."
