"""Streamlit 화면 시나리오 테스트 (AppTest). API 키 없이 실행한다.

1) 키 없음: 안내가 뜨고 입력이 막히는지 (F2012)
2) 가짜 LLM · 임베딩: 앨범 선택 → 질의응답 → 사실 판정 → 디깅 → 컬렉션 현황 (F2009 ~ F2012)
   smoke_offline 이 만든 테스트용 Chroma(data/cache/test_chroma)를 쓴다.

실행: python -m tests.smoke_offline && python -m tests.ui_apptest
"""
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "apps" / "streamlit" / "streamlit_app.py"
os.environ["RAG_PATHS__CHROMA_DIR"] = "data/cache/test_chroma"
os.environ["CHROMA_HOST"] = ""  # .env 에 서버 설정이 있어도 테스트는 로컬 테스트용 DB 만 쓴다
os.environ["OPENAI_API_KEY"] = ""  # 빈 값으로 두면 .env 가 덮어쓰지 않아 '키 없음' 상태를 재현한다

from langchain_core.embeddings import DeterministicFakeEmbedding  # noqa: E402
from langchain_core.messages import AIMessage  # noqa: E402
from streamlit.testing.v1 import AppTest  # noqa: E402

from crate.core import llm  # noqa: E402
from crate.data_prep import domain  # noqa: E402

failures: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))
    if not ok:
        failures.append(name)


def texts(at: AppTest) -> str:
    parts = [e.value for e in at.markdown] + [e.value for e in at.caption] + [e.value for e in at.title]
    parts += [e.value for e in at.error] + [e.value for e in at.warning] + [e.value for e in at.info]
    return "\n".join(str(p) for p in parts)


class FakeChat:
    def invoke(self, messages):
        system, user = messages[0].content, messages[-1].content
        if "검색어를 만든다" in system:
            return AIMessage('[{"query": "DJ Premier", "lang": "en"}]')
        if "자료 조사원" in system:
            return AIMessage('[{"id": 1, "reason": "프로듀서"}]')
        if "추천 담당" in system:
            ids = re.findall(r"ID (Q\d+)", user)[:3]
            return AIMessage("[" + ",".join(f'{{"id": "{i}", "reason": "조건과 일치"}}' for i in ids) + ', {"id": "Q0", "reason": "후보 밖"}]')
        if "팩트체커" in system:
            return AIMessage("판정: 일부 사실\n수상 기록은 확인되지만 부문이 다르다 [근거 1].")
        return AIMessage("일매틱은 1994년 발매작이다 [근거 1]. 프로듀서로 DJ 프리미어가 참여했다 [근거 2].")


def run_no_key() -> None:
    print("\n[시나리오 1] API 키 없음")
    at = AppTest.from_file(str(APP), default_timeout=60).run()
    check("예외 없이 렌더링", not at.exception, str(at.exception))
    check("키 누락 안내 표시", "API 키가 설정되지 않았습니다" in texts(at))
    check("첫 화면 제목", any("외국 힙합 아카이브" in t.value for t in at.title))
    illmatic = next(it for it in domain.load_items() if it["title"] == "Illmatic")
    at.sidebar.selectbox[0].set_value(illmatic["id"]).run()
    check("앨범 선택 후 예외 없음", not at.exception, str(at.exception))
    check("채팅 입력 비활성화", at.chat_input[0].proto.disabled)
    at.button(key="home_btn").click().run()
    check("홈 버튼 → 첫 화면 · 앨범 선택 해제",
          any("외국 힙합 아카이브" in t.value for t in at.title) and at.sidebar.selectbox[0].value is None,
          str(at.sidebar.selectbox[0].value))


def run_with_fakes() -> None:
    print("\n[시나리오 2] 가짜 LLM · 임베딩")
    os.environ["OPENAI_API_KEY"] = "sk-test-not-used"
    from crate.service import answer_cache
    answer_cache.clear()   # 지난 실행이 남긴 답변 캐시가 첫 질문을 가로채지 않도록
    fake = FakeChat()
    emb = DeterministicFakeEmbedding(size=256)
    llm.chat_model = lambda role="default": fake
    llm.embeddings = lambda: emb

    illmatic = next(it for it in domain.load_items() if it["title"] == "Illmatic")
    at = AppTest.from_file(str(APP), default_timeout=180).run()
    check("키 안내 사라짐", "API 키가 설정되지 않았습니다" not in texts(at))
    at.sidebar.selectbox[0].set_value(illmatic["id"]).run()
    check("앨범 헤더", any(t.value == "Illmatic" for t in at.title))
    check("미리듣기 트랙 선택 · 재생 버튼", len(at.sidebar.selectbox) == 2 and len(at.sidebar.get("audio")) == 0)
    check("샘플 계보 그래프 (수록곡 → 원곡)", len(at.get("graphviz_chart")) == 1 and not at.exception)
    recs = [b for b in at.button if (b.key or "").startswith(f"rec_{illmatic['id']}_")]
    check("이 앨범이 좋았다면 · 추천 카드", len(recs) >= 3 and not at.exception, str(len(recs)))
    at.button(key=f"lin_ask_{illmatic['id']}").click().run()
    check("샘플 질문 버튼 → 그 샘플에 대한 질문이 바로 전송", not at.exception and any(
        "샘플링했어?" in m.markdown[0].value for m in at.chat_message if m.markdown), str(at.exception))
    at.button(key=f"play_{illmatic['id']}").click().run()
    check("재생 → 사이드바 맨 위 미니 플레이어", len(at.sidebar.get("audio")) == 1)
    at.switch_page("app_pages/collection.py").run()
    check("다른 페이지에서도 미니 플레이어 유지 (백그라운드 재생)", len(at.sidebar.get("audio")) == 1)
    at.switch_page("app_pages/archive.py").run()
    check("예시 질문 칩 표시", len(at.button_group) >= 2 or "pills" in str(at), str(len(at.button_group)))

    at.chat_input[0].set_value("이 앨범의 프로듀서는 누구야?").run()
    check("질의응답 예외 없음", not at.exception, str(at.exception))
    body = texts(at)
    check("근거 번호 배지 + 호버 툴팁 링크", ":orange-badge[[근거 1](" in body and '"(앨범 메타데이터)' in body)
    panels = [e.label for e in at.expander] + [s.label for s in at.status]
    check("근거 목록 표시 (인용된 근거만)", "답변에 사용한 근거 2건" in panels, str(panels))
    check("출처 유형 구분 배지", "앨범 메타데이터" in body and "위키백과" in body)
    check("진행 상태 완료 라벨", any("근거 2건 인용" in s.label for s in at.status), str([s.label for s in at.status]))

    at.chat_input[0].set_value("이 앨범의 프로듀서는 누구야?").run()
    check("재질문 시 재수집 없음 표시", any("이미 수집된 문서" in s.label for s in at.status), str([s.label for s in at.status]))
    for _ in range(2):   # 새 대화의 첫 질문은 저장되고, 대화를 지운 뒤 같은 질문을 하면 저장된 답변을 쓴다
        next(b for b in at.run().button if b.label == "대화 지우기").click().run()
        at.chat_input[0].set_value("이 앨범의 프로듀서는 누구야").run()
    check("새 대화에서 같은 질문 → 저장된 답변 재사용 (LLM 호출 없음)", any("저장된 답변 재사용" in s.label for s in at.status),
          str([s.label for s in at.status]))

    mode = next(w for w in at.button_group if w.key == "mode")
    mode.set_value("compare").run()
    rtd = next(it for it in domain.load_items() if it["title"] == "Ready to Die")
    check("비교: 앨범을 고르기 전에는 입력 비활성화", at.chat_input[0].disabled and not at.exception, str(at.exception))
    at.selectbox(key=f"cmp_{illmatic['id']}").set_value(rtd["id"]).run()
    at.chat_input[0].set_value("프로듀싱 위주로").run()
    check("비교: 질문 · 비교 대상 표시 · 예외 없음",
          not at.exception and any("Ready to Die" in c.value and "비교" in c.value for c in at.caption), str(at.exception))
    mode = next(w for w in at.button_group if w.key == "mode")
    mode.set_value("factcheck").run()
    at.chat_input[0].set_value("일매틱은 그래미 최우수 랩 앨범상을 받았다").run()
    check("사실 판정 예외 없음", not at.exception, str(at.exception))
    check("판정 배지", "판정 · 일부 사실" in texts(at))

    tpab = next(it for it in domain.load_items() if it["title"] == "To Pimp a Butterfly")
    at.sidebar.selectbox[0].set_value(tpab["id"]).run()
    check("앨범을 바꾸면 이전 대화가 섞이지 않음", "프로듀서는 누구야" not in texts(at))
    at.sidebar.selectbox[0].set_value(illmatic["id"]).run()
    check("앨범을 다시 바꿔도 첫 선택이 바로 반영", any(t.value == "Illmatic" for t in at.title), str([t.value for t in at.title]))
    check("원래 앨범으로 돌아오면 대화 유지", "프로듀서는 누구야" in texts(at))

    at.sidebar.slider[0].set_value(3).run()
    at.sidebar.slider[0].set_value(5).run()
    check("검색 설정을 연달아 바꿔도 반영", at.session_state["prefs"]["top_k"] == 5, str(at.session_state["prefs"]))

    # 생성 도중 다른 위젯을 눌러 스크립트가 다시 실행되면 질문만 남는다 → 안내 + 다시 시도
    at.session_state["chats"][illmatic["id"]].append({"role": "user", "mode": "qa", "content": "중단된 질문"})
    at.run()
    check("중단된 질문 안내 표시", any("중단되었습니다" in w.value for w in at.warning))
    at.button(key="retry_btn").click().run()
    hist = at.session_state["chats"][illmatic["id"]]
    check("다시 시도 → 답변 생성", hist[-1]["role"] == "assistant" and hist[-2]["content"] == "중단된 질문"
          and not any("중단되었습니다" in w.value for w in at.warning))

    # 답변이 오류로 끝났으면 오류 아래 '다시 시도' → 같은 질문을 다시 보내 답변
    at.session_state["chats"][illmatic["id"]] += [{"role": "user", "mode": "qa", "content": "오류가 난 질문"},
                                                  {"role": "assistant", "mode": "qa", "result": None, "error": "LLM 서버에 연결하지 못했습니다."}]
    at.run()
    check("오류 답변 아래 다시 시도 버튼", any(b.key == f"retry_err_{illmatic['id']}" for b in at.button), str([b.key for b in at.button][-6:]))
    at.button(key=f"retry_err_{illmatic['id']}").click().run()
    hist = at.session_state["chats"][illmatic["id"]]
    check("다시 시도 → 오류 대신 답변", hist[-1]["role"] == "assistant" and hist[-1].get("result") and not hist[-1].get("error")
          and hist[-2]["content"] == "오류가 난 질문" and sum(1 for m in hist if m.get("content") == "오류가 난 질문") == 1)

    at.switch_page("app_pages/explore.py").run()
    check("디깅 화면", any(t.value == "디깅" for t in at.title), str(at.exception))
    at.text_input[0].set_value("90년대 이스트코스트 붐뱁 앨범")
    at.button[0].click().run()
    check("디깅 예외 없음", not at.exception, str(at.exception))
    labels = [b.label for b in at.button]
    check("후보 밖 ID 는 버리고 3건만 카드로", labels.count("이 앨범과 대화하기") == 3, str(labels))

    at.switch_page("app_pages/collection.py").run()
    check("컬렉션 현황 예외 없음", not at.exception, str(at.exception))
    check("지표 표시", len(at.metric) == 5, str([m.label for m in at.metric]))

    at.switch_page("app_pages/people.py").run()
    check("아티스트 페이지 예외 없음", not at.exception, str(at.exception))
    at.selectbox(key="person_pick").set_value("Q194220").run()   # Nas
    check("인물 선택 → 디스코그래피 · 지표", not at.exception and any(m.label == "크레이트 속 앨범" for m in at.metric), str(at.exception))
    at.chat_input[0].set_value("커리어는 어떻게 변해 왔어?").run()
    check("인물 질문 → 답변 · 근거 검증 버튼", not at.exception and any(b.label == "근거 검증하기" for b in at.button),
          str(at.exception) or str([b.label for b in at.button][:8]))
    at.switch_page("app_pages/samples.py").run()
    check("샘플 원곡 페이지 예외 없음", not at.exception, str(at.exception))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    run_no_key()
    run_with_fakes()
    print(f"\n결과: {'모두 통과' if not failures else '실패 ' + str(failures)}")
    sys.exit(1 if failures else 0)
