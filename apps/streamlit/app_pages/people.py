"""아티스트 · 프로듀서 페이지: 디스코그래피 타임라인 · 프로듀서 참여작 · 자주 함께한 사람 · 인물 질문(근거 포함)."""
import streamlit as st

from crate.data_prep import domain
from crate.service import people
from crate.service import rag_service as svc
from apps.streamlit import components as ui

index = domain.people_index()
by_id = domain.items_by_id()
ranked = [r["id"] for r in people.people(limit=len(index))]


def label(pid: str) -> str:
    p = index[pid]
    ko = f" ({p['name_ko']})" if p["name_ko"] else ""
    return f"{p['name']}{ko} · 앨범 {len(p['as_artist'])}" + (f" · 프로듀싱 {len(p['as_producer'])}" if p["as_producer"] else "")


def pick(pid: str) -> None:
    st.session_state.person_pick = pid


st.title("아티스트")
st.caption("크레이트 속 앨범의 아티스트와 프로듀서입니다. 인물을 고르면 디스코그래피와 함께한 사람을 보고, 그 인물에 대해 근거와 함께 물을 수 있습니다.")
pid = st.selectbox("인물", ranked, index=None, key="person_pick", format_func=label, placeholder="이름으로 찾기 (예: Kanye, Dr. Dre)")

if not pid:
    st.subheader("참여 앨범이 많은 인물")
    with st.container(horizontal=True, gap="small"):
        for q in ranked[:24]:
            st.button(index[q]["name"], key=f"pp_{q}", on_click=pick, args=(q,), type="tertiary", icon=":material/person:")
    st.stop()

prof = people.profile(pid)
st.header(prof["name"] + (f" · {prof['name_ko']}" if prof["name_ko"] else ""))
with st.container(horizontal=True):
    st.metric("크레이트 속 앨범", len(prof["as_artist"]), border=True)
    st.metric("프로듀서로 참여", len(prof["as_producer"]), border=True)
    if prof["years"]:
        st.metric("활동 연도", f"{prof['years'][0]}–{prof['years'][1]}", border=True)
if prof["tags"]:
    st.markdown(" ".join(f":gray-badge[{t['label']} {t['count']}]" for t in prof["tags"]))
if prof["documents"]:
    st.caption("인물 문서 · " + " · ".join(f"[{d['title']}]({d['url']})" for d in prof["documents"]))


def album_grid(album_ids: list[str], key: str) -> None:
    cols = st.columns(6)
    for i, aid in enumerate(album_ids):
        it = by_id[aid]
        with cols[i % 6]:
            ui.album_art(it)
            if st.button(f"{it.get('year') or '?'} · {it['title']}", key=f"{key}_{aid}", type="tertiary"):
                st.session_state.selected_item = aid
                st.switch_page("app_pages/archive.py")


if prof["as_artist"]:
    st.subheader("디스코그래피", help="크레이트 속 앨범 · 발매 순")
    album_grid(prof["as_artist"], "pa")
if prof["as_producer"]:
    st.subheader("프로듀서로 참여한 앨범")
    album_grid(prof["as_producer"], "pp")
if prof["collaborators"]:
    st.subheader("자주 함께한 사람")
    with st.container(horizontal=True, gap="small"):
        for c in prof["collaborators"]:
            st.button(f"{c['name']} · {c['count']}", key=f"pc_{c['id']}", on_click=pick, args=(c["id"],), type="tertiary",
                      icon=":material/person:")

st.subheader(f"{prof['name']}에 대해 묻기")
answers = st.session_state.setdefault("person_answers", {})
choice = st.pills("예시 질문", prof["suggestions"], key=f"ps_{pid}", label_visibility="collapsed")
prompt = st.chat_input(f"{prof['name']}에 대해 무엇이든 물어보세요", max_chars=500) or choice
if prompt:
    with st.status("근거를 모으는 중", expanded=False) as box:
        try:
            answers[pid] = {"question": prompt, "result": svc.ask(f"{domain.ENTITY_PREFIX}{pid}", prompt, mode="person",
                                                                   progress=lambda m: box.update(label=m))}
            box.update(label=ui.summary_label(answers[pid]["result"]), state="complete")
        except Exception as exc:  # 안내 문구만 (NF2004)
            answers[pid] = {"question": prompt, "error": svc.user_message(exc)}
            box.update(label="처리하지 못했습니다", state="error")
if pid in answers:
    a = answers[pid]
    with st.chat_message("user", avatar=":material/person:"):
        st.markdown(ui.md_escape(a["question"]))
    with st.chat_message("assistant", avatar=":material/forum:"):
        if a.get("error"):
            st.error(a["error"], icon=":material/error:")
        else:
            ui.render_result(a["result"])
