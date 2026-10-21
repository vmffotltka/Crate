"""디깅: 자연어 조건으로 앨범 탐색 (F2011). 카드를 누르면 그 앨범의 대화로 이어진다."""
import streamlit as st

from crate.data_prep import domain
from crate.service import rag_service as svc
from apps.streamlit import components as ui

st.set_page_config(layout="wide")

by_id = domain.items_by_id()
status = svc.system_status()
issue = svc.blocking_issue(status)


def open_album(item_id: str) -> None:
    st.session_state.selected_item = item_id


st.title("디깅")
st.caption(
    "원하는 앨범을 말로 설명하세요. 조건을 연도 · 장르 · 아티스트 · 프로듀서로 나눠 메타데이터를 거르고 "
    "유사도 검색 후보를 더한 뒤, 조건을 모두 만족하는 앨범만 골라 이유와 함께 보여 드립니다."
)
if issue:
    ui.blocking_notice(issue)

with st.form("explore_form", border=False):
    with st.container(horizontal=True, vertical_alignment="bottom"):
        condition = st.text_input(
            "찾는 앨범", placeholder="예) 90년대 이스트코스트 붐뱁 앨범", label_visibility="collapsed",
            max_chars=200, disabled=bool(issue),
        )
        submitted = st.form_submit_button("찾기", icon=":material/search:", type="primary", disabled=bool(issue))
def on_example() -> None:
    st.session_state.explore_pending = st.session_state.explore_example


st.pills("예시 조건", domain.EXPLORE_EXAMPLES, key="explore_example", label_visibility="collapsed",
         disabled=bool(issue), on_change=on_example)

query = condition.strip() if submitted and condition.strip() else st.session_state.pop("explore_pending", None)
if query:
    with st.status(f"‘{query}’ 조건으로 디깅 중", expanded=True) as box:
        def progress(message: str) -> None:
            box.update(label=message)
            st.caption(f":material/chevron_right: {ui.md_escape(message)}")

        try:
            st.session_state.explore_result = svc.explore(query, progress)
            st.session_state.explore_error = None
            r = st.session_state.explore_result
            box.update(label=f"후보 {r['candidates']}건 중 {len(r['picks'])}건 선별 · {r['elapsed']}초",
                       state="complete", expanded=False)
        except Exception as exc:
            st.session_state.explore_error = svc.user_message(exc)
            box.update(label="처리하지 못했습니다", state="error", expanded=False)

if st.session_state.get("explore_error"):
    st.error(st.session_state.explore_error, icon=":material/error:")

result = st.session_state.get("explore_result")
if result:
    st.subheader(f"‘{ui.md_escape(result['condition'])}’")
    picks = [p for p in result["picks"] if p["item_id"] in by_id]
    if not picks:
        st.info("조건을 모두 만족하는 앨범을 찾지 못했습니다. 조건을 조금 넓혀 보세요.", icon=":material/search_off:")
    else:
        st.caption(f"후보 {result['candidates']}건(메타데이터 필터 {result.get('filter_hits', 0)}건 + 유사도 검색) 중 "
                   f"조건을 모두 만족한 {len(picks)}건입니다.")
        for row in range(0, len(picks), 3):
            cols = st.columns(3)
            for col, p in zip(cols, picks[row : row + 3]):
                it = by_id[p["item_id"]]
                with col.container(border=True, height="stretch"):
                    ui.album_tile(it, p["reason"])
                    if st.button("이 앨범과 대화하기", key=f"go_{it['id']}", icon=":material/forum:",
                                 on_click=open_album, args=(it["id"],)):
                        st.switch_page("app_pages/archive.py")
