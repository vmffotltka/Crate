"""CRATE — 근거로 말하는 외국 힙합 아카이브 (Streamlit 진입점).

실행 (프로젝트 루트에서): streamlit run apps/streamlit/streamlit_app.py
"""
import logging
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))  # 프로젝트 루트: crate · apps 패키지를 찾도록

import streamlit as st  # noqa: E402

from apps.streamlit import components as ui  # noqa: E402
from crate.core.config import settings  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

st.set_page_config(page_title="CRATE · 외국 힙합 아카이브", page_icon=str(HERE / "assets" / "logo_icon.svg"), layout="centered")
st.logo(str(HERE / "assets" / "logo.svg"), icon_image=str(HERE / "assets" / "logo_icon.svg"), size="large")

# 사용자별 상태는 여기서 한 번만 초기화한다.
if "chats" not in st.session_state:
    st.session_state.chats = {}           # {앨범 ID: [메시지, ...]} — 앨범별로 대화 기록을 분리 (F2009)
if "selected_item" not in st.session_state:
    st.session_state.selected_item = None
if "prefs" not in st.session_state:
    cfg = settings()["retrieval"]
    st.session_state.prefs = {"top_k": cfg["top_k"], "search_type": cfg["search_type"]}

if "now_playing" not in st.session_state:
    st.session_state.now_playing = None  # {"item_id", "index"} — 페이지를 옮겨도 이어지는 미리듣기

page = st.navigation(
    [
        st.Page("app_pages/archive.py", title="아카이브", icon=":material/album:", default=True),
        st.Page("app_pages/explore.py", title="디깅", icon=":material/manage_search:"),
        st.Page("app_pages/people.py", title="아티스트", icon=":material/person:"),
        st.Page("app_pages/samples.py", title="샘플 원곡", icon=":material/graph_3:"),
        st.Page("app_pages/collection.py", title="컬렉션 현황", icon=":material/insights:"),
    ],
    position="top",
)

# 미니 플레이어는 페이지보다 먼저, 사이드바 맨 위 같은 자리에 그린다 → 페이지를 옮겨도 재생이 끊기지 않는다
with st.sidebar:
    if ui.now_playing_panel():
        st.session_state.selected_item = st.session_state.now_playing["item_id"]
        st.switch_page("app_pages/archive.py")

page.run()
