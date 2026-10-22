"""API 키 없이 파이프라인 전체를 점검하는 스모크 테스트.

임베딩 · 채팅 모델만 가짜로 바꾸고, 위키백과 수집 · 청킹 · Chroma 색인 · 검색 · LangGraph 는 실제로 돈다.
테스트용 Chroma 는 data/cache/test_chroma 에 따로 만든다(실제 chroma_db 와 섞이지 않음).

실행: python -m tests.smoke_offline
"""
import os
import shutil
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEST_DB = ROOT / "data" / "cache" / "test_chroma"
os.environ["RAG_PATHS__CHROMA_DIR"] = str(TEST_DB.relative_to(ROOT))  # config 로드 전에 덮어쓰기
os.environ["CHROMA_HOST"] = ""  # .env 에 서버 설정이 있어도 테스트는 로컬 테스트용 DB 만 쓴다

from langchain_core.embeddings import DeterministicFakeEmbedding  # noqa: E402
from langchain_core.messages import AIMessage  # noqa: E402

from crate.core import llm  # noqa: E402


class FakeChat:
    """시스템 프롬프트로 역할을 알아보고 정해진 출력을 돌려준다."""

    def __init__(self):
        self.answer_override: str | None = None

    def invoke(self, messages):
        system = messages[0].content
        if "검색어를 만든다" in system and "[이전 대화]" in messages[1].content:
            # 이전 대화가 있으면 지시어를 푼 질문과 어휘 검색어를 함께 돌려준다
            return AIMessage('{"standalone": "DJ Premier 가 Illmatic 에서 프로듀싱한 다른 곡은?",'
                             ' "rewrite_en": "Which other Illmatic songs did DJ Premier produce?",'
                             ' "keywords": ["DJ Premier", "Illmatic", "album"],'
                             ' "queries": [{"query": "DJ Premier", "lang": "en", "reason": "프로듀서"}]}')
        if "검색어를 만든다" in system:
            return AIMessage('[{"query": "DJ Premier", "lang": "en", "reason": "프로듀서"},'
                             ' {"query": "Queensbridge Houses", "lang": "en", "reason": "성장 배경"},'
                             ' {"query": "붐뱁", "lang": "ko", "reason": "장르"}]')
        if "자료 조사원" in system:
            # 코드펜스가 붙은 출력도 파싱되는지 함께 확인
            return AIMessage('```json\n[{"id": 1, "reason": "프로듀서 문서"}, {"id": 6, "reason": "퀸스브리지"}]\n```')
        if self.answer_override is not None:
            return AIMessage(self.answer_override)
        return AIMessage("일매틱의 주요 프로듀서는 DJ 프리미어 등이다 [근거 1]. 그는 갱 스타 출신이다 [근거 3, 4].")


fake_chat = FakeChat()
fake_emb = DeterministicFakeEmbedding(size=256)
llm.chat_model = lambda role="default": fake_chat
llm.embeddings = lambda: fake_emb

from crate.collect import pipeline  # noqa: E402
from crate.core.config import settings  # noqa: E402
from crate.data_prep import domain  # noqa: E402
from crate.rag import graph, retrieve  # noqa: E402
from crate.vectorstore import store  # noqa: E402

failures: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))
    if not ok:
        failures.append(name)


def index_meta(items: list[dict]) -> None:
    from langchain_core.documents import Document

    docs = [Document(page_content=domain.item_text(it), metadata=domain.item_metadata(it)) for it in items]
    store.store("meta").add_documents(docs, ids=[it["id"] for it in items])


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    shutil.rmtree(TEST_DB, ignore_errors=True)

    items = domain.load_items()
    illmatic = next(it for it in items if it["title"] == "Illmatic")
    tpab = next(it for it in items if it["title"] == "To Pimp a Butterfly")

    print("\n[4.1] 메타데이터 색인")
    subset = list({it["id"]: it for it in items[:50] + [illmatic, tpab]}.values())
    index_meta(subset)
    n1 = store.count("meta")
    index_meta(subset)
    n2 = store.count("meta")
    check("재색인해도 건수 불변", n1 == n2, f"{n1} → {n2}")

    print("\n[4.2] 문서 수집과 색인")
    q = "이 앨범의 프로듀서 DJ Premier는 어떤 사람이고, 나스가 자란 퀸스브리지는 어떤 곳이야?"
    steps: list[str] = []
    r1 = pipeline.collect_for_question(illmatic, q, progress=steps.append)
    print("  진행 상태:", " / ".join(steps))
    print("  검색어(프롬프트 1):", [f"{x['query']}({x['lang']})" for x in r1.queries])
    print("  후보:", [f"{c['title']}({c['lang']})" for c in r1.candidates])
    print("  선별(프롬프트 2):", [s["title"] for s in r1.selected])
    print("  색인:", [(d["title"], d["lang"], d["chunks"], "항목문서" if d["own"] else "") for d in r1.indexed])
    print("  폐기:", [(d["title"], d["reason"]) for d in r1.discarded][:6], "...")
    own = [d for d in r1.indexed if d["own"]]
    check("항목 자체 문서(위키 ko · en + MusicBrainz) 항상 색인", len(own) == 3,
          str([(d["source_type"], d["lang"]) for d in own]))

    print("\n[F2016] 여러 문서 출처 결합")
    mb_rows = store.raw_collection("docs").get(where={"source_type": "musicbrainz"}, include=["documents", "metadatas"])
    check("MusicBrainz 청크 색인", len(mb_rows["ids"]) > 0, f"{len(mb_rows['ids'])}개")
    check("수록곡 청크는 트랙 단위로 자르고 머리말 유지",
          all(d.startswith("[Illmatic 수록곡") and "앨범: Illmatic" in d for d in mb_rows["documents"]),
          mb_rows["metadatas"][0]["section"])
    check("곡별 프로듀서 · 샘플 정보 포함", any("N.Y. State of Mind" in d and "DJ Premier" in d and "Donald Byrd" in d
                                         for d in mb_rows["documents"]))
    from crate.rag.evidence import build_evidence
    ev_mb = build_evidence([{"id": i, "content": d, "metadata": m} for i, d, m in
                            zip(mb_rows["ids"], mb_rows["documents"], mb_rows["metadatas"])])
    check("근거에 출처 종류 구분 표시", {e.source_label for e in ev_mb} == {"MusicBrainz"})
    check("선별된 문서만 추가 색인", len(r1.indexed) - len(own) == len(r1.selected) - sum(1 for d in r1.discarded if "미만" in d["reason"]))

    r2 = pipeline.collect_for_question(illmatic, q)
    check("같은 질문 재질문 시 재수집 없음 (NF2002)", not r2.indexed and len(r2.skipped_queries) == len(r1.queries),
          f"건너뛴 검색어 {len(r2.skipped_queries)}개")

    ids = store.raw_collection("docs").get(where={"item_id": illmatic["id"]}, include=[])["ids"]
    check("청크 ID 형식 항목ID:문서ID:순번", all(i.count(":") == 2 and i.startswith(illmatic["id"] + ":") for i in ids), ids[0])

    en_doc = next(d for d in own if d["lang"] == "en")
    wiki_doc = pipeline.WikipediaSource().fetch(illmatic["wiki"]["en"], "en")
    before = store.count("docs", where={"doc_id": en_doc["doc_id"]})
    settings()["chunking"].update(chunk_size=500, chunk_overlap=100)
    after = pipeline.index_document(illmatic, wiki_doc, pipeline.OWN_QUERY, own=True)
    left = store.count("docs", where={"doc_id": en_doc["doc_id"]})
    settings()["chunking"].update(chunk_size=1000, chunk_overlap=200)
    check("청크 크기 변경 시 청크 수 변화 · 옛 청크 삭제", after != before and left == after, f"{before} → {after} (남은 {left})")

    print("\n[4.3] 답변과 근거")
    state = graph.run(illmatic["id"], q)
    ev = state["evidence"]
    print("  근거 목록:", [(e["n"], e["source_label"], e["title"][:40], e["section"][:25]) for e in ev])
    check("근거 1 = 선택 항목 메타데이터", ev[0]["source_type"] == "meta" and ev[0]["chunk_id"] == illmatic["id"])
    check("근거 수 = 메타 1 + Top-k", len(ev) == 1 + settings()["retrieval"]["top_k"], str(len(ev)))
    check("외부 문서는 선택 항목 범위만", all(e["chunk_id"].startswith(illmatic["id"] + ":") for e in ev[1:]))
    check("인용된 근거만 표시", [e["n"] for e in state["cited"]] == [1, 3, 4], str([e["n"] for e in state["cited"]]))
    ev3 = graph.run(illmatic["id"], q, top_k=3)["evidence"]
    check("Top-k 변경 반영", len(ev3) == 4, str(len(ev3)))
    mmr = retrieve.retrieve(illmatic["id"], q, search_type="mmr")
    check("MMR 검색 동작", len(mmr) == 1 + settings()["retrieval"]["top_k"], str([e.chunk_id.split(":", 1)[1] for e in mmr[1:]]))

    fake_chat.answer_override = "제공된 문서에서 확인되지 않습니다."
    s = graph.run(illmatic["id"], "나스의 신발 사이즈는?")
    check("인용 없는 답변 감지", s["no_citation"] and not s["cited"])
    fake_chat.answer_override = None

    s = graph.run(tpab["id"], "이 앨범 프로듀서는?")
    check("문서 미수집 항목도 메타데이터 근거로 동작", len(s["evidence"]) == 1 and s["evidence"][0]["chunk_id"] == tpab["id"])

    print("\n[추가] 이어지는 질문 · 어휘 검색")
    hist = [{"role": "user", "text": "N.Y. State of Mind 는 누가 만들었어?"},
            {"role": "assistant", "text": "DJ 프리미어가 프로듀싱했습니다.[근거 2][근거 3] " + "가" * 600}]
    block = pipeline.format_history(hist)
    check("이전 대화 블록: 근거 표기 제거 · 길이 제한", "[근거" not in block and "N.Y. State of Mind" in block and "…" in block)
    check("이전 대화 없으면 블록 없음", pipeline.format_history([]) == "")
    plan = pipeline.extract_queries(illmatic, "그 사람이 만든 다른 곡은?", hist)
    check("지시어를 푼 질문(standalone)", plan.standalone.startswith("DJ Premier"), plan.standalone)
    check("어휘 검색어에서 앨범 제목 · 일반 단어 제외", plan.keywords == ["DJ Premier"], str(plan.keywords))
    plain = pipeline.extract_queries(illmatic, "프로듀서는 누구야?")
    check("이전 대화 없으면 질문 그대로", plain.standalone == "프로듀서는 누구야?" and plain.keywords == [])
    vec = [fake_emb.embed_query("DJ Premier")]
    lex = retrieve._lexical(illmatic["id"], ["Donald Byrd"], vec, 8)
    check("어휘 검색: 이름이 든 수록곡(MusicBrainz) 청크를 찾음",
          bool(lex) and lex[0]["metadata"]["source_type"] == "musicbrainz", str([x["metadata"]["section"] for x in lex][:3]))
    curly = [m.group(1).strip() for d in mb_rows["documents"]
             for m in re.finditer(r"\d+\. ([^|(]*’[^|(]*) \(", d)]
    if curly:  # MusicBrainz 는 곡 제목에 ’ 를 쓴다 → 사용자가 ' 로 써도 찾아야 한다
        found = retrieve._lexical(illmatic["id"], [curly[0].replace("’", "'")], vec, 8)
        check("어휘 검색: 아포스트로피 표기 차이(' ’) 무시", bool(found), curly[0])
    ev_kw = retrieve.retrieve(illmatic["id"], "프로듀서", keywords=["Donald Byrd"])
    check("어휘 검색 결과가 근거에 합쳐짐", any(e.source_type == "musicbrainz" for e in ev_kw))

    print("\n[추가] 샘플 계보")
    from crate.collect.musicbrainz import parse_track_line
    from crate.service import samples
    t = parse_track_line("2. N.Y. State of Mind (4:53) | 아티스트: Nas | 프로듀서: DJ Premier | "
                         "샘플 원곡: Donald Byrd – Flight Time; Joe Chambers – Mind Rain | 이 곡을 샘플링한 곡: Nas – The Message")
    check("수록곡 줄 → 구조 (제목 · 길이 제거 · 프로듀서 · 샘플 · 역샘플)",
          t["title"] == "N.Y. State of Mind" and t["credits"]["프로듀서"] == ["DJ Premier"]
          and [s["title"] for s in t["samples"]] == ["Flight Time", "Mind Rain"] and t["sampled_by"][0]["title"] == "The Message", str(t))
    check("원곡 키는 대소문자 · 아포스트로피 표기 무시",
          samples.original_key("Isaac Hayes", "Walk On By") == samples.original_key("isaac hayes", "Walk on By")
          and samples.original_key("A", "Life’s") == samples.original_key("A", "Life's"))
    lin = samples.lineage(illmatic["id"])
    nysom = next((x for x in (lin or {}).get("tracks", []) if x["title"] == "N.Y. State of Mind"), None)
    check("앨범 샘플 계보: 수록곡 → 원곡", bool(nysom) and any(s["title"] == "Mind Rain" for s in nysom["samples"]),
          str(lin["stats"] if lin else None))
    top = samples.top_originals(3)
    check("가장 많이 샘플링된 원곡: 앨범 수 내림차순", [o["albums"] for o in top["originals"]] == sorted([o["albums"] for o in top["originals"]], reverse=True))

    print("\n[추가] 캐시로 복원 (빠른 실행)")
    from crate.collect import reindex
    full = store.count("docs")
    s1 = reindex.rebuild(workers=2, progress=lambda _m: None, skip_existing=True)
    check("이어서 복원: 이미 다 있으면 새로 색인하지 않음", s1["docs"] == 0 and s1["kept"] > 0 and store.count("docs") == full,
          f"kept {s1['kept']} · docs {s1['docs']}")
    # 컬렉션을 통째로 지우면(로컬 폴더 모드) 다른 컬렉션의 색인 파일이 어긋날 수 있어, 청크만 모두 지운다
    store.delete_where("docs", {"chunk_index": {"$gte": 0}})
    check("복원 전 문서 청크 0", store.count("docs") == 0, str(store.count("docs")))
    s2 = reindex.rebuild(workers=2, progress=lambda _m: None)
    # 앞의 청크 크기 실험(500자)으로 색인된 문서는 현재 설정(1,000자)으로 다시 잘리므로 청크 수가 원래보다 적을 수 있다
    check("빈 DB 를 캐시로 다시 채움 (묶음 색인)",
          s2["failed"] == 0 and s2["skipped"] == 0 and s2["docs"] > 0 and store.count("docs") == s2["chunks_after"],
          f"문서 {s2['docs']} · 청크 {store.count('docs')} (복원 전 {full})")

    print("\n[추가] 근거 검증 문장 나누기")
    from crate.service import rag_service as svc
    claims = svc.answer_claims("DJ 프리미어는 Eric B. & Rakim 의 곡을 썼습니다.[근거 2][근거 3] 루프는 Mind Rain 에서 왔습니다. [근거 4]\n"
                               "| 발매 | 1994년 Columbia [근거 1] | 1994년 Bad Boy [근거 2] |\n근거 없는 문장입니다.")
    check("근거 번호가 붙은 문장만 · 약어(B.)에서 안 자름 · 띄어 쓴 근거도 같은 문장",
          [c["cited"] for c in claims] == [[2, 3], [4], [1], [2]] and claims[0]["text"].startswith("DJ 프리미어는 Eric B. & Rakim"),
          str([(c["text"][:20], c["cited"]) for c in claims]))

    print("\n[추가] 크레이트 분류")
    tags = domain.item_tags({"genres": ["East Coast hip-hop", "boom bap", "jazz rap"]})
    check("장르 → 스타일 · 지역 분류", set(tags) == {"east", "boombap", "jazz"}, str(tags))
    check("'hip-hop' 만 있는 앨범은 분류 없음", domain.item_tags({"genres": ["hip-hop"]}) == [])
    cat = domain.tag_catalog(domain.load_items())
    check("분류 목록: 스타일이 먼저, 묶음 안은 앨범 수 순",
          [c["group"] for c in cat] == sorted([c["group"] for c in cat], key=lambda g: g != "style")
          and all(a["count"] >= b["count"] for a, b in zip(cat, cat[1:]) if a["group"] == b["group"]))

    print("\n[추가] 근거 검증 문장 표시 (Streamlit)")
    from apps.streamlit.components import mark_weak_claims
    ans = "DJ 프리미어가 프로듀싱했습니다.[근거 2] 피아노 루프는 Mind Rain 에서 왔습니다.[근거 3] 녹음은 1993년에 끝났습니다.[근거 4]"
    marked, n = mark_weak_claims(ans, {"claims": [
        {"text": "DJ 프리미어가 프로듀싱했습니다.", "verdict": "supported"},
        {"text": "피아노 루프는 Mind Rain 에서 왔습니다.", "verdict": "partial"},
        {"text": "녹음은 1993년에 끝났습니다.", "verdict": "unsupported"}]})
    check("부분 → 주황 · 근거 약함 → 빨강, 지지는 그대로",
          n == 2 and ":orange[피아노 루프는" in marked and ":red[녹음은" in marked and ":green[" not in marked
          and marked.startswith("DJ 프리미어가") and "[근거 3]" in marked, marked)
    check("검증 결과가 없으면 본문 그대로", mark_weak_claims(ans, None) == (ans, 0))

    print("\n[그래프 구조]")
    g = graph.build_graph().get_graph()
    print(g.draw_mermaid())
    check("그래프 노드 = retrieve, generate", {n for n in g.nodes if not n.startswith("__")} == {"retrieve", "generate"})

    print(f"\n결과: {'모두 통과' if not failures else '실패 ' + str(failures)}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
