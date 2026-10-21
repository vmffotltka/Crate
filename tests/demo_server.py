"""화면 확인용 데모 서버: 가짜 LLM · 임베딩을 꽂은 채로 Streamlit 앱을 띄운다 (API 키 불필요).

같은 프로세스에서 서버를 띄워야 바꿔 끼운 core.llm 이 앱 스크립트에도 적용된다.
smoke_offline 이 만든 테스트용 Chroma(data/cache/test_chroma)를 쓴다. 실제 chroma_db 는 건드리지 않는다.

실행: python -m tests.demo_server [포트]
"""
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ["RAG_PATHS__CHROMA_DIR"] = "data/cache/test_chroma"
os.environ["CHROMA_HOST"] = ""  # .env 에 서버 설정이 있어도 데모 · 테스트는 로컬 테스트용 DB 만 쓴다
os.environ.setdefault("OPENAI_API_KEY", "sk-demo-not-used")

from langchain_core.embeddings import DeterministicFakeEmbedding  # noqa: E402
from langchain_core.messages import AIMessage  # noqa: E402

from crate.core import llm  # noqa: E402

DEMO_ANSWER = (
    "《Illmatic》의 프로덕션은 당시 뉴욕 언더그라운드를 대표하던 프로듀서들이 나눠 맡았습니다 [근거 1]. "
    "DJ 프리미어(DJ Premier), 라지 프로페서(Large Professor), 피트 록(Pete Rock), 큐팁(Q-Tip), L.E.S. 가 참여했고, "
    "나스(Nas) 자신도 일부 곡을 함께 만들었습니다 [근거 1][근거 2].\n\n"
    "녹음은 1992~1993년 뉴욕의 여러 스튜디오에서 진행됐으며 [근거 2], 재즈 샘플과 붐뱁 드럼이 "
    "퀸스브리지에서 자란 나스의 이야기와 맞물린다는 평가를 받았습니다 [근거 3]. "
    "각 프로듀서가 곡별로 어떤 장비를 썼는지는 제공된 문서에서 확인되지 않습니다."
)


class DemoChat:
    def invoke(self, messages):
        system, user = messages[0].content, messages[-1].content
        if "검색어를 만든다" in system:
            return AIMessage('[{"query": "DJ Premier", "lang": "en", "reason": "프로듀서"}]')
        if "자료 조사원" in system:
            return AIMessage('[{"id": 1, "reason": "프로듀서 문서"}]')
        if "추천 담당" in system:
            ids = re.findall(r"ID (Q\d+)", user)[:5]
            return AIMessage("[" + ",".join(f'{{"id": "{i}", "reason": "조건에 맞는 장르와 발매 시기"}}' for i in ids) + "]")
        if "팩트체커" in system:
            return AIMessage("판정: 거짓\n《Illmatic》은 발매 첫 주 빌보드 200 12위로 데뷔했습니다 [근거 1]. 1위 데뷔는 사실이 아닙니다 [근거 2].")
        if "청취 가이드" in system:
            return AIMessage("## 한 줄 소개\n퀸스브리지 출신 스무 살 래퍼의 데뷔작으로, 90년대 이스트코스트의 교과서로 불립니다 [근거 1].\n\n"
                             "## 만들어진 배경\n1992~1993년 뉴욕에서 녹음됐습니다 [근거 2].\n\n## 사운드와 프로덕션\n제공된 문서에서 확인되지 않습니다.")
        return AIMessage(DEMO_ANSWER)


llm.chat_model = lambda role="default": DemoChat()
_emb = DeterministicFakeEmbedding(size=256)
llm.embeddings = lambda: _emb

if __name__ == "__main__":
    from streamlit.web import bootstrap

    port = sys.argv[1] if len(sys.argv) > 1 else "8599"
    os.chdir(ROOT)
    bootstrap.load_config_options(flag_options={"server.port": int(port), "server.headless": True,
                                                "browser.gatherUsageStats": False})
    bootstrap.run(str(ROOT / "apps" / "streamlit" / "streamlit_app.py"), False, [], {})
