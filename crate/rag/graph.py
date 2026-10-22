"""LangGraph RAG 파이프라인: retrieve → generate 두 노드 (F2007).

mode 에 따라 생성 프롬프트만 바뀐다.
- qa        : 질의응답 (프롬프트 3)
- guide     : 청취 가이드 (특화 기능)
- factcheck : 사실 여부 판정 (특화 기능)
"""
from functools import lru_cache
from typing import Callable, Literal, TypedDict

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph

from crate.core import llm
from crate.data_prep import domain, prompts
from crate.rag.evidence import Evidence, cited_evidence, format_for_prompt
from crate.rag.retrieve import retrieve, retrieve_compare, retrieve_person, retrieve_sample

Mode = Literal["qa", "guide", "factcheck", "compare", "person", "sample"]

PROMPTS = {
    "qa": (prompts.ANSWER_SYSTEM, prompts.ANSWER_USER),
    "guide": (prompts.GUIDE_SYSTEM, prompts.GUIDE_USER),
    "factcheck": (prompts.FACTCHECK_SYSTEM, prompts.FACTCHECK_USER),
    "compare": (prompts.COMPARE_SYSTEM, prompts.COMPARE_USER),
    "person": (prompts.PERSON_SYSTEM, prompts.PERSON_USER),
    "sample": (prompts.SAMPLE_SYSTEM, prompts.SAMPLE_USER),
}


class RAGState(TypedDict, total=False):
    item_id: str
    question: str
    mode: Mode
    search_query: str      # 비어 있으면 question 으로 검색
    extra_queries: list[str]  # 함께 검색할 문장 (프롬프트 1 의 영어 검색문)
    keywords: list[str]       # 어휘 검색할 고유명사 (프롬프트 1)
    compare_with: str         # compare 모드: 비교할 두 번째 앨범 ID
    subject_title: str        # person 모드: 답변 프롬프트에 넣을 인물 이름 (item_id 는 "E:<QID>")
    top_k: int | None
    search_type: str | None
    evidence: list[dict]   # 검색된 근거 전체
    answer: str
    cited: list[dict]      # 답변에 실제 인용된 근거
    no_citation: bool


def retrieve_node(state: RAGState) -> dict:
    query = state.get("search_query") or state["question"]
    if state.get("mode") == "sample":
        ev = retrieve_sample(state["item_id"], query, state.get("top_k"), state.get("search_type"),
                             state.get("extra_queries"), state.get("keywords"))
        return {"evidence": [e.to_dict() for e in ev]}
    if state.get("mode") == "person":
        ev = retrieve_person(state["item_id"], query, state.get("top_k"), state.get("search_type"),
                             state.get("extra_queries"), state.get("keywords"))
        return {"evidence": [e.to_dict() for e in ev]}
    if state.get("mode") == "compare" and state.get("compare_with"):
        ev = retrieve_compare(state["item_id"], state["compare_with"], query, state.get("top_k"), state.get("search_type"),
                              state.get("extra_queries"), state.get("keywords"))
        return {"evidence": [e.to_dict() for e in ev]}
    ev = retrieve(state["item_id"], query, state.get("top_k"), state.get("search_type"), state.get("extra_queries"),
                  state.get("keywords"))
    return {"evidence": [e.to_dict() for e in ev]}


def generate_node(state: RAGState) -> dict:
    evidence = [Evidence(**e) for e in state.get("evidence", [])]
    system, user = PROMPTS[state.get("mode", "qa")]
    by_id = domain.items_by_id()
    item = by_id.get(state["item_id"])
    title = domain.display_name(item) if item else (state.get("subject_title") or state["item_id"])
    if state.get("mode") == "compare" and state.get("compare_with") in by_id:
        title = f"앨범 A: {title}\n앨범 B: {domain.display_name(by_id[state['compare_with']])}"
    messages = [
        SystemMessage(system),
        HumanMessage(user.format(
            item_title=title,
            evidence=format_for_prompt(evidence),
            question=state["question"],
        )),
    ]
    answer = llm.chat_model("answer").invoke(messages).content.strip()
    cited = cited_evidence(answer, evidence)
    return {"answer": answer, "cited": [e.to_dict() for e in cited], "no_citation": not cited}


@lru_cache(maxsize=1)
def build_graph():
    g = StateGraph(RAGState)
    g.add_node("retrieve", retrieve_node)
    g.add_node("generate", generate_node)
    g.add_edge(START, "retrieve")
    g.add_edge("retrieve", "generate")
    g.add_edge("generate", END)
    return g.compile()


def run(item_id: str, question: str, mode: Mode = "qa", search_query: str = "",
        top_k: int | None = None, search_type: str | None = None, extra_queries: list[str] | None = None,
        keywords: list[str] | None = None, compare_with: str | None = None, subject_title: str | None = None,
        on_token: Callable[[str], None] | None = None,
        on_evidence: Callable[[list[dict]], None] | None = None) -> RAGState:
    """그래프 실행. on_token · on_evidence 가 있으면 스트림 모드로 돌려
    retrieve 가 끝나는 즉시 근거를, generate 의 LLM 토큰을 생성되는 대로 넘긴다 (그래프 구조는 그대로)."""
    inputs = {
        "item_id": item_id, "question": question, "mode": mode, "search_query": search_query,
        "top_k": top_k, "search_type": search_type, "extra_queries": extra_queries or [], "keywords": keywords or [],
        "compare_with": compare_with or "", "subject_title": subject_title or "",
    }
    if on_token is None and on_evidence is None:
        return build_graph().invoke(inputs)
    final: RAGState = {}
    for kind, data in build_graph().stream(inputs, stream_mode=["messages", "updates", "values"]):
        if kind == "messages":
            chunk, meta = data
            if on_token and meta.get("langgraph_node") == "generate" and isinstance(chunk.content, str) and chunk.content:
                on_token(chunk.content)
        elif kind == "updates" and on_evidence and "retrieve" in data:
            on_evidence(data["retrieve"]["evidence"])
        elif kind == "values":
            final = data
    return final
