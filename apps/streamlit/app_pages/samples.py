"""샘플 원곡 페이지: 크레이트에서 같은 원곡을 쓴 곡들(발매 순)과, 그 샘플에 대한 질문(근거 포함)."""
import streamlit as st

from crate.data_prep import domain
from crate.service import rag_service as svc
from crate.service import samples
from apps.streamlit import components as ui

by_id = domain.items_by_id()
top = samples.top_originals(300)["originals"]
keys = [o["key"] for o in top]
names = {o["key"]: o for o in top}

st.title("샘플 원곡")
st.caption("크레이트 속 곡들이 샘플링한 원곡입니다. 원곡을 고르면 그 원곡을 쓴 곡을 발매 순으로 보고, 샘플을 어떻게 썼는지 근거와 함께 물을 수 있습니다. "
           "샘플 관계: MusicBrainz (CC0)")
key = st.selectbox("원곡", keys, index=None, key="sample_pick", placeholder="원곡 제목 · 아티스트로 찾기",
                   format_func=lambda k: f"{names[k]['title']} — {names[k]['artist']} · {names[k]['albums']}장")
if not key:
    st.dataframe([{"원곡": o["title"], "아티스트": o["artist"], "샘플링한 앨범 수": o["albums"]} for o in top[:20]],
                 hide_index=True, width="stretch")
    st.stop()

o = samples.original(key)
st.header(f"{o['title']} · {o['artist']}")
st.caption(f"크레이트 앨범 {o['albums']}장의 곡 {len(o['uses'])}개가 이 원곡을 샘플링했습니다"
           + (f" · {o['years'][0]}–{o['years'][1]}" if o["years"] else ""))
for u in o["uses"]:
    it = by_id[u["item_id"]]
    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        st.markdown(f":orange[**{u['year'] or '?'}**]")
        st.markdown(f"**{ui.md_escape(u['track'])}** · {ui.md_escape(it['title'])} — {ui.md_escape(', '.join(it['artists']))}"
                    + (f"  \n:gray[프로듀서 {ui.md_escape(', '.join(u['producers']))}]" if u["producers"] else ""))
        if st.button("앨범 열기", key=f"so_{u['item_id']}_{u['track']}", type="tertiary", icon=":material/album:"):
            st.session_state.selected_item = u["item_id"]
            st.switch_page("app_pages/archive.py")

st.subheader("이 샘플에 대해 묻기")
answers = st.session_state.setdefault("sample_answers", {})
suggested = [f"이 곡들은 “{o['title']}”을 각각 어떻게 샘플링했어?", f"“{o['title']}”을 크레이트에서 가장 먼저 쓴 곡은 뭐야?"]
choice = st.pills("예시 질문", suggested, key=f"ss_{key}", label_visibility="collapsed")
prompt = st.chat_input("이 샘플에 대해 물어보세요", max_chars=500) or choice
if prompt:
    with st.status("근거를 모으는 중", expanded=False) as box:
        try:
            answers[key] = {"question": prompt, "result": svc.ask(key, prompt, mode="sample", progress=lambda m: box.update(label=m))}
            box.update(label=ui.summary_label(answers[key]["result"]), state="complete")
        except Exception as exc:  # 안내 문구만 (NF2004)
            answers[key] = {"question": prompt, "error": svc.user_message(exc)}
            box.update(label="처리하지 못했습니다", state="error")
if key in answers:
    a = answers[key]
    with st.chat_message("user", avatar=":material/person:"):
        st.markdown(ui.md_escape(a["question"]))
    with st.chat_message("assistant", avatar=":material/graph_3:"):
        if a.get("error"):
            st.error(a["error"], icon=":material/error:")
        else:
            ui.render_result(a["result"])
