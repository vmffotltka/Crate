"""아카이브: 앨범 선택 + 앨범별 대화 (F2009), 청취 가이드 · 사실 판정 (F2010), 진행 상태 · 안내 (F2012)."""
import queue
import random
import re
import threading
import time
from datetime import date

import streamlit as st

from crate.collect import pipeline
from crate.data_prep import domain
from crate.data_prep.previews import PreviewSource
from crate.service import rag_service as svc
from apps.streamlit import components as ui

st.set_page_config(layout="centered")

items = domain.load_items()
by_id = domain.items_by_id()
status = svc.system_status()
issue = svc.blocking_issue(status)
prefs = st.session_state.prefs


@st.cache_resource
def preview_source() -> PreviewSource:
    return PreviewSource()  # 호출 간격(3초)을 세션 전체에서 지키도록 하나만 둔다


def previews_panel(item: dict) -> None:
    """수록곡 30초 미리듣기 (iTunes). 캐시에 없으면 버튼을 눌렀을 때만 찾는다(처음엔 몇 초 걸림)."""
    src = preview_source()
    data = src.cached(item["id"])
    with st.expander("수록곡 미리듣기", icon=":material/headphones:", expanded=bool(data and data["available"])):
        if data is None and st.button("미리듣기 찾기", icon=":material/search:", key=f"pv_{item['id']}", type="tertiary"):
            with st.spinner("iTunes에서 앨범을 찾는 중"):
                try:
                    data = src.get(item)
                except Exception:
                    st.caption("미리듣기를 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.")
        if data is None:
            st.caption("곡마다 30초씩 들어 볼 수 있습니다.")
        elif not data["available"]:
            st.caption("이 앨범은 미리듣기를 찾지 못했습니다.")
        else:
            tracks = data["tracks"]
            i = st.selectbox("트랙", range(len(tracks)), key=f"track_{item['id']}", label_visibility="collapsed",
                             format_func=lambda k: f"{tracks[k]['n'] or k + 1}. {tracks[k]['title']}")
            np_ = st.session_state.get("now_playing") or {}
            playing_here = np_.get("item_id") == item["id"] and np_.get("index") == i
            st.button("재생 중" if playing_here else "이 곡 재생", icon=":material/graphic_eq:" if playing_here else ":material/play_arrow:",
                      key=f"play_{item['id']}", type="primary", disabled=playing_here,
                      on_click=ui.set_now_playing, args=(item["id"], i))
            st.caption(f"{data['attribution']} · 곡마다 30초 · 페이지를 옮겨도 사이드바 맨 위에서 계속 재생됩니다 · "
                       f"[Apple Music에서 열기]({tracks[i]['url'] or data['album']['url']})")


def select_item(item_id: str) -> None:
    st.session_state.selected_item = item_id


def go_home() -> None:
    st.session_state.selected_item = None


def clear_chat(item_id: str) -> None:
    st.session_state.chats[item_id] = []


def retry_last(item_id: str) -> None:
    """답을 만들던 중 화면이 새로 실행되면(다른 위젯을 눌렀을 때) 질문만 남는다. 그 질문을 다시 보낸다."""
    history = st.session_state.chats[item_id]
    if history and history[-1]["role"] == "user":
        msg = history.pop()
        st.session_state.retry_prompt = (msg["content"], msg["mode"])


def retry_failed(item_id: str) -> None:
    """마지막 답변이 오류로 끝났으면, 그 질문 · 오류 한 쌍을 지우고 같은 질문을 다시 보낸다."""
    history = st.session_state.chats[item_id]
    if len(history) >= 2 and history[-1].get("error") and history[-2]["role"] == "user":
        history.pop()
        msg = history.pop()
        st.session_state.retry_prompt = (msg["content"], msg["mode"])


def on_pick() -> None:
    st.session_state.selected_item = st.session_state.album_picker


def on_pref(name: str) -> None:
    prefs[name] = st.session_state[f"pref_{name}"]


# ?album=Q847541 딥링크: 처음 들어올 때만 URL 의 앨범을 연다.
if "deep_link_done" not in st.session_state:
    st.session_state.deep_link_done = True
    if st.query_params.get("album") in by_id:
        st.session_state.selected_item = st.query_params["album"]

# 위젯 상태는 페이지를 떠나면 지워지므로, 오래 유지할 값(selected_item, prefs)에서 매번 다시 채운다.
# 위젯 key 를 고정해야 값이 바뀌어도 위젯 정체성이 유지되어 첫 선택이 무시되지 않는다.
current = st.session_state.selected_item if st.session_state.selected_item in by_id else None
if current:
    st.query_params["album"] = current  # 지금 보는 앨범을 주소창에 남겨 공유할 수 있게
else:
    st.query_params.pop("album", None)
if "album_picker" not in st.session_state or st.session_state.album_picker != current:
    st.session_state.album_picker = current  # None 이면 첫 앨범이 아니라 '선택 안 함'으로 보인다
for name in ("search_type", "top_k"):
    if f"pref_{name}" not in st.session_state:
        st.session_state[f"pref_{name}"] = prefs[name]

# ------------------------------------------------------------------ 사이드바
with st.sidebar:
    st.selectbox(
        "질문할 앨범",
        list(by_id),
        key="album_picker",
        on_change=on_pick,
        format_func=lambda i: domain.display_name(by_id[i]),
        placeholder="제목이나 아티스트로 검색",
    )

    sidebar_card = st.empty()  # 답변 후 수집 문서 수가 바뀌므로 페이지 끝에서 채운다

    with st.expander("검색 설정", icon=":material/tune:"):
        st.segmented_control(
            "검색 방식", ["similarity", "mmr"], key="pref_search_type", required=True,
            on_change=on_pref, args=("search_type",),
            format_func=lambda s: "유사도" if s == "similarity" else "MMR (다양성)",
        )
        st.slider("외부 문서 근거 수 (Top-k)", 2, 12, key="pref_top_k", on_change=on_pref, args=("top_k",))
        st.caption("앨범 메타데이터 1건은 항상 근거에 포함됩니다. 기본값은 config/settings.json 에서 바꿉니다.")

    st.caption(
        f":material/database: 메타데이터 색인 {status['meta_indexed']}/{status['items']}건 · "
        f"문서 청크 {status['doc_chunks']:,}개"
    )

if issue:
    ui.blocking_notice(issue)

# ------------------------------------------------------------------ 앨범 미선택: 첫 화면
if not current:
    text_col, deck_col = st.columns([3, 2], vertical_alignment="center", gap="large")
    with text_col:
        st.caption(":orange[FOREIGN HIP-HOP · EVIDENCE FIRST]")
        with st.container(gap=None):  # 한글은 글자 단위로 줄이 바뀌므로 줄바꿈 위치를 정해 둔다
            st.title("근거로 말하는")
            st.title("외국 힙합 아카이브")
        st.caption(
            f"앨범 {len(items)}장의 메타데이터와, 질문할 때마다 모으는 위키백과 · MusicBrainz 문서를 근거로 답합니다. "
            "모든 답에는 출처가 붙고, 문서로 확인되지 않는 건 모른다고 말합니다."
        )
        with st.container(border=True):
            st.markdown("**crate** · 크레이트 — LP 를 담아 두는 레코드 상자")
            st.caption(f"프로듀서들이 샘플을 찾아 상자를 뒤지던 것(*crate digging*)처럼, 앨범 {len(items):,}장을 근거와 함께 뒤져 봅니다.")
    with deck_col:
        st.image(ui.turntable_svg("crate", "CRATE", colors=("#d9480f", "#5c1d07")), width=260)
    with st.container(horizontal=True, gap="medium"):
        for icon, name, desc in ui.MODE_META.values():
            with st.container(border=True, height="stretch"):
                st.markdown(f"#### {icon} {name}")
                st.caption(desc)

    st.subheader("오늘의 크레이트")
    st.caption("인지도 상위 앨범 중 매일 여섯 장을 골라 둡니다. 왼쪽에서 다른 앨범을 직접 고를 수도 있습니다.")
    pool = sorted(items, key=lambda it: -it["sitelinks"])[:120]
    today = random.Random(date.today().toordinal()).sample(pool, k=min(6, len(pool)))
    for row in range(0, len(today), 3):
        cols = st.columns(3)
        for col, it in zip(cols, today[row : row + 3]):
            with col.container(border=True, height="stretch"):
                ui.album_tile(it)
                st.button("이 앨범 열기", key=f"open_{it['id']}", icon=":material/arrow_forward:",
                          on_click=select_item, args=(it["id"],), type="tertiary")
    st.stop()

# ------------------------------------------------------------------ 앨범 선택: 대화
item = by_id[current]
history = st.session_state.chats.setdefault(current, [])

with st.container(horizontal=True, vertical_alignment="center", gap="small"):
    st.button("홈", icon=":material/arrow_back:", type="tertiary", on_click=go_home, key="home_btn")
    st.caption(f"{ui.md_escape(', '.join(item['artists']))} / **{ui.md_escape(item['title'])}**")
record_col, head_col = st.columns([1, 4], vertical_alignment="center", gap="medium")
with record_col:
    ui.album_art(item)
    st.caption(domain.COVER_ATTRIBUTION)
with head_col:
    ui.album_header(item)


def ask_sample(prompt_text: str) -> None:
    st.session_state.mode = "qa"
    st.session_state.retry_prompt = (prompt_text, "qa")   # 다음 실행에서 이 질문을 바로 보낸다


ui.lineage_section(current, ask_sample, select_item)
ui.recs_section(current, select_item)
with st.container(horizontal=True, vertical_alignment="center"):
    mode = st.segmented_control(
        "모드", list(ui.MODE_META), default="qa", required=True, key="mode",
        format_func=lambda m: f"{ui.MODE_META[m][0]} {ui.MODE_META[m][1]}", label_visibility="collapsed",
    )
    st.space("stretch")
    if history:
        st.button("대화 지우기", icon=":material/delete_sweep:", type="tertiary", on_click=clear_chat, args=(current,))
st.caption(f"{ui.mode_label(mode)} · {ui.MODE_META[mode][2]}")
ui.disclaimer()

def followup_chips(result: dict, key: str) -> None:
    """가장 최근 답변 아래 '이어서 물어보기' 칩. 누르면 그 질문을 바로 보낸다(질의응답 모드)."""
    if not result.get("followups"):
        return
    st.caption(":material/subdirectory_arrow_right: 이어서 물어보기")
    with st.container(horizontal=True, gap="small"):
        for j, q in enumerate(result["followups"]):
            st.button(q, key=f"{key}_{j}", on_click=ask_sample, args=(q,))


for idx, msg in enumerate(history):
    if msg["role"] == "user":
        with st.chat_message("user", avatar=":material/person:"):
            st.caption(ui.mode_label(msg["mode"]))
            if msg.get("compare_with") in by_id:
                st.caption(f":green[:material/compare_arrows: **{ui.md_escape(by_id[msg['compare_with']]['title'])}** 와 비교]")
            st.markdown(ui.md_escape(msg["content"]))
    else:
        with st.chat_message("assistant", avatar=ui.MODE_AVATAR[msg["mode"]]):
            if msg.get("error"):
                st.error(msg["error"], icon=":material/error:")
                if idx == len(history) - 1:
                    st.button("다시 시도", icon=":material/refresh:", key=f"retry_err_{current}", on_click=retry_failed, args=(current,))
            else:
                st.caption(f":material/check: {ui.summary_label(msg['result'])}")
                ui.render_result(msg["result"])
                ui.verify_section(msg["result"], f"vf_{current}_{idx}")
                if idx == len(history) - 1:
                    followup_chips(msg["result"], f"fu_{current}_{idx}")

# 답 없이 끝난 질문: 생성 중에 다른 위젯을 눌러 스크립트가 다시 실행된 경우
if history and history[-1]["role"] == "user":
    with st.chat_message("assistant", avatar=":material/album:"):
        st.warning("답변을 만드는 도중에 화면이 새로 실행되어 중단되었습니다.", icon=":material/pause_circle:")
        st.button("다시 시도", icon=":material/refresh:", key="retry_btn", on_click=retry_last, args=(current,))

# 이 모드로 아직 묻지 않았으면 예시를 띄운다. 질문이 들어오면 자리를 비운다.
choice = None
suggestion_slot = st.empty()
if not issue and not any(m["mode"] == mode for m in history):
    suggestions = [s.format(title=item["title"]) for s in domain.SUGGESTIONS[mode]]
    choice = suggestion_slot.pills("예시 질문", suggestions, key=f"sug_{current}_{mode}", label_visibility="collapsed")

placeholder = {
    "qa": f"{item['title']}에 대해 무엇이든 물어보세요",
    "guide": "원하는 가이드 방향을 적어 주세요 (예: 샘플 위주로)",
    "factcheck": "판정할 주장을 적어 주세요",
    "compare": "비교할 관점을 적어 주세요 (예: 프로듀싱 위주로)",
}[mode]
compare_id = None
if mode == "compare":   # 두 앨범 비교: 두 번째 앨범을 고른다
    others = [it["id"] for it in items if it["id"] != current]
    compare_id = st.selectbox(
        "비교할 앨범", others, index=None, key=f"cmp_{current}", placeholder="제목 · 아티스트로 찾기",
        format_func=lambda i: f"{by_id[i]['title']} — {', '.join(by_id[i]['artists'])} ({by_id[i].get('year') or '?'})",
    )
    if not compare_id:
        placeholder = "먼저 비교할 앨범을 고르세요"
elif any(h.get("result") for h in history):   # 답이 하나라도 있으면 이어서 물을 수 있다고 알려 준다
    placeholder = "이어서 물어보세요 — 예: 그 프로듀서가 만든 다른 곡은?"
prompt = st.chat_input(placeholder, disabled=bool(issue) or (mode == "compare" and not compare_id),
                       submit_mode="disable", max_chars=500) or choice
if retry := st.session_state.pop("retry_prompt", None):
    prompt, mode = retry

if prompt:
    suggestion_slot.empty()
    if history and history[-1]["role"] == "user":
        history.pop()  # 중단된 질문은 새 질문으로 대체
    # 이 앨범의 최근 대화(최대 3왕복) — "그 사람", "그 곡" 같은 지시어를 푸는 데만 쓴다
    past = [{"role": "user", "text": h["content"]} if h["role"] == "user" else
            {"role": "assistant", "text": h["result"]["answer"][:1500]}
            for h in history if h["role"] == "user" or h.get("result")][-6:]
    history.append({"role": "user", "mode": mode, "content": prompt, "compare_with": compare_id})
    with st.chat_message("user", avatar=":material/person:"):
        st.caption(ui.mode_label(mode))
        if compare_id:
            st.caption(f":green[:material/compare_arrows: **{ui.md_escape(by_id[compare_id]['title'])}** 와 비교]")
        st.markdown(ui.md_escape(prompt))

    with st.chat_message("assistant", avatar=ui.MODE_AVATAR[mode]):
        result, error = None, None
        box = st.status("근거를 모으는 중", expanded=True)
        answer_slot = st.empty()  # 답변이 생성되는 대로 채운다 (스트리밍)

        # 생성은 백그라운드 스레드에서, 화면은 이 스크립트가 30ms 마다 그린다.
        # 게이트웨이가 토큰을 몇 개씩 묶어 보내므로, 받은 글(received)을 쌓아 두고 밀린 양에 비례해 조금씩 풀어
        # 보여줘야(shown) 끊기지 않고 일정한 속도로 흐른다. 스레드는 Streamlit 을 건드리지 않고 큐에만 넣는다.
        events: queue.Queue = queue.Queue()

        def work(question=prompt, ask_mode=mode, item_id=current, k=prefs["top_k"], st_type=prefs["search_type"], past=past,
                 other=compare_id):
            try:
                events.put(("done", svc.ask(item_id, question, ask_mode, lambda m: events.put(("progress", m)),
                                            top_k=k, search_type=st_type, history=past, compare_with=other,
                                            on_token=lambda t: events.put(("token", t)),
                                            on_evidence=lambda ev: events.put(("evidence", ev)))))
            except Exception as exc:  # 화면에는 안내 문구만 (NF2004)
                events.put(("error", svc.user_message(exc)))

        threading.Thread(target=work, daemon=True).start()
        received, shown, evidence, finished = "", "", [], False
        carry, tick = 0.0, time.monotonic()
        while not (finished and len(shown) >= len(received)):
            try:
                kind, data = events.get(timeout=0.03)
            except queue.Empty:
                kind, data = None, None
            if kind == "progress":
                box.update(label=data)
                box.caption(f":material/chevron_right: {ui.md_escape(data)}")
            elif kind == "evidence":
                evidence = data
            elif kind == "token":
                if not received:
                    box.update(label="답변 작성 중", expanded=False)
                received += data
            elif kind == "done":
                result, finished = data, True
            elif kind == "error":
                error, finished, received, shown = data, True, "", ""
            # 모델이 빨라 글이 몰려 오므로, 밀린 글을 약 1초에 걸쳐(최소 초당 40자) 시간 기준으로 푼다
            now = time.monotonic()
            dt, tick = min(0.1, now - tick), now
            backlog = len(received) - len(shown)
            carry = carry + min(500 * dt, max(40 * dt, backlog * dt / 0.9)) if backlog > 0 else 0.0  # 초당 40~500자
            if backlog > 0 and carry >= 1:
                shown = received[: len(shown) + int(carry)]
                carry -= int(carry)
                visible = re.sub(r"\[[^\]\n]*$", "", shown)  # 덜 도착한 [근거 … 표기는 닫힐 때까지 숨긴다
                answer_slot.markdown(ui.with_cite_badges(visible, evidence) + " ▌")
        if error:
            box.update(label="처리하지 못했습니다", state="error", expanded=False)
        else:
            box.update(label=ui.summary_label(result), state="complete", expanded=False)
        answer_slot.empty()
        if error:
            st.error(error, icon=":material/error:")
        else:
            ui.render_result(result)
            ui.verify_section(result, f"vf_{current}_new_{len(history)}")
            with st.spinner("이어서 물어볼 질문을 고르는 중", show_time=False):
                result["followups"] = svc.followups(
                    current, (result.get("retrieval") or {}).get("standalone") or result["question"], result["answer"],
                    [f"{e['title']} > {e['section']}" if e.get("section") else e["title"] for e in result["cited"]])
            followup_chips(result, f"fu_{current}_new_{len(history)}")
    history.append({"role": "assistant", "mode": mode, "result": result, "error": error})
    if choice:  # 예시 질문으로 시작했으면 예시 칩을 걷어내기 위해 다시 그린다
        st.rerun()

# ------------------------------------------------------------------ 사이드바 앨범 카드 (최신 수집 상태)
with sidebar_card.container():
    ui.album_card_sidebar(item, pipeline.collected_documents(current))
    previews_panel(item)
    same_artist = [it for it in items if it["id"] != current and set(it["artists"]) & set(item["artists"])]
    if same_artist:
        with st.container(gap="xxsmall"):
            # 제목이 두 줄로 넘어가도 목록처럼 읽히도록 왼쪽 정렬 (tertiary 버튼은 기본이 가운데 정렬)
            st.html("<style>[class*='st-key-same_'] button{justify-content:flex-start;text-align:left;width:100%}"
                    "[class*='st-key-same_'] button p{text-align:left}</style>")
            st.caption(f"{ui.md_escape(item['artists'][0])}의 다른 앨범")
            for it in sorted(same_artist, key=lambda x: x.get("year") or 0)[:6]:
                st.button(f"{it['title']} · {it.get('year')}", key=f"same_{it['id']}", type="tertiary",
                          icon=":material/album:", on_click=select_item, args=(it["id"],))
