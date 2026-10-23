"""Streamlit 화면 공통 컴포넌트 (UI 영역). 서비스 결과(dict)를 받아 그리기만 한다."""
import re

import streamlit as st

from crate.data_prep import domain
from crate.rag.evidence import CITE_RE

SOURCE_STYLE = {  # 출처 유형 → (배지 색, 아이콘)
    "meta": ("violet", ":material/album:"),
    "wikipedia": ("blue", ":material/menu_book:"),
    "musicbrainz": ("green", ":material/queue_music:"),
}
VERDICT_STYLE = {  # 사실 판정 → (배지 색, 아이콘)
    "사실": ("green", ":material/check_circle:"),
    "거짓": ("red", ":material/cancel:"),
    "일부 사실": ("orange", ":material/rule:"),
    "확인 불가": ("gray", ":material/help:"),
}
MODE_META = {
    "qa": (":material/forum:", "질의응답", "앨범에 대해 묻고, 수집한 문서를 근거로 답을 받습니다."),
    "guide": (":material/headphones:", "청취 가이드", "처음 듣는 사람을 위한 배경 · 사운드 · 감상 포인트를 근거와 함께 정리합니다."),
    "factcheck": (":material/fact_check:", "사실 판정", "소문이나 기록이 사실인지 문서 근거로 판정합니다."),
    "compare": (":material/compare_arrows:", "앨범 비교", "다른 앨범과 나란히 놓고 프로듀서 · 샘플 · 주제 · 평가를 근거로 비교합니다."),
}
# 모드별 색 · 답변 아바타 (웹과 같은 색 체계: 질의응답 주황 · 청취 가이드 보라 · 사실 판정 파랑)
MODE_COLOR = {"qa": "orange", "guide": "violet", "factcheck": "blue", "compare": "green"}
MODE_AVATAR = {"qa": ":material/forum:", "guide": ":material/headphones:", "factcheck": ":material/fact_check:",
               "compare": ":material/compare_arrows:"}


def mode_label(mode: str) -> str:
    icon, name, _ = MODE_META[mode]
    return f":{MODE_COLOR[mode]}[{icon} **{name}**]"


LANG_LABEL = {"ko": "한국어", "en": "영어"}
SOURCE_NAMES = {"meta": domain.META_SOURCE_LABEL, "wikipedia": "위키백과", "musicbrainz": "MusicBrainz"}


# 앨범마다 고정된 색 (web/app.js 의 PALETTE · hash 와 같은 규칙이라 두 화면에서 같은 색이 나온다)
PALETTE = [("#d9480f", "#5c1d07"), ("#7c3aed", "#2e1065"), ("#0f766e", "#042f2e"), ("#b45309", "#3b1503"), ("#be123c", "#4c0519"),
           ("#1d4ed8", "#172554"), ("#4d7c0f", "#1a2e05"), ("#a16207", "#3d1f05"), ("#475569", "#0f172a"), ("#9d174d", "#500724")]


def album_colors(item_id: str) -> tuple[str, str]:
    h = 2166136261
    for ch in item_id:
        h = ((h ^ ord(ch)) * 16777619) & 0xFFFFFFFF
    return PALETTE[h % len(PALETTE)]


def initials(title: str) -> str:
    words = re.sub(r"[^\w ]", " ", title).split()
    return "".join(w[0] for w in words[:2]).upper() or "♪"


def turntable_svg(item_id: str, mark: str, spinning: bool = True, deck: bool = True,
                  colors: tuple[str, str] | None = None) -> str:
    """턴테이블(또는 레코드만) SVG. spinning 이면 SMIL 로 33⅓ RPM 회전(레코드 · 라벨만 돌고 반사광 · 톤암은 고정).
    Streamlit 은 오디오 재생 상태를 알 수 없으므로 재생과 연동하지 않는 장식용으로만 쓴다."""
    c1, c2 = colors or album_colors(item_id)
    cx, cy = (92, 104) if deck else (100, 100)
    rot = (f'<animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" to="360 {cx} {cy}" '
           f'dur="1.8s" repeatCount="indefinite"/>') if spinning else ""
    grooves = "".join(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#1b1714" stroke-width="0.7"/>' for r in range(34, 80, 2))
    bands = "".join(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#3a332d" stroke-width="0.9"/>' for r in (46, 60, 72))
    size = 15 if len(mark) <= 2 else max(8, int(30 / len(mark)))
    font = "font-family=\"'Arial Black','Segoe UI Black',Impact,sans-serif\" font-weight=\"900\""
    deck_parts = ""
    if deck:
        deck_parts = """
  <rect x="2" y="2" width="196" height="196" rx="18" fill="url(#plinth)"/>
  <rect x="2.5" y="2.5" width="195" height="195" rx="17.5" fill="none" stroke="#3a322b" stroke-width="1"/>
  <circle cx="18" cy="182" r="4" fill="#ff9a5a"><animate attributeName="opacity" values="1;.6;1" dur="2.4s" repeatCount="indefinite"/></circle>"""
    arm = ""
    if deck:
        arm = """
  <g filter="url(#shadow)">
    <circle cx="176" cy="122" r="5" fill="#201d1a" stroke="#4a423a" stroke-width="1.5"/>
    <rect x="166" y="8" width="20" height="16" rx="3.5" fill="#7f766d" stroke="#3d3630" stroke-width="1.5"/>
    <path d="M176 24 L176 36 L172 128 L158 150" fill="none" stroke="#ddd5cb" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>
    <rect x="147" y="146" width="17" height="11" rx="2.5" fill="#ebe4da" transform="rotate(32 155 151)"/>
    <circle cx="176" cy="32" r="8" fill="#262320" stroke="#6f665d" stroke-width="2.5"/>
  </g>"""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200" width="200" height="200">
  <defs>
    <linearGradient id="plinth" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#2f2821"/><stop offset=".7" stop-color="#161311"/></linearGradient>
    <linearGradient id="lab" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/></linearGradient>
    <radialGradient id="labhi" cx=".3" cy=".2" r=".8"><stop offset="0" stop-color="#fff" stop-opacity=".28"/><stop offset=".55" stop-color="#fff" stop-opacity="0"/></radialGradient>
    <filter id="shadow" x="-20%" y="-20%" width="140%" height="140%"><feDropShadow dx="1.5" dy="3" stdDeviation="2" flood-opacity=".6"/></filter>
  </defs>{deck_parts}
  <circle cx="{cx}" cy="{cy}" r="88" fill="#7a7067"/><circle cx="{cx}" cy="{cy}" r="86" fill="#1a1714"/>
  <g>{rot}
    <circle cx="{cx}" cy="{cy}" r="86" fill="none" stroke="#fff4e6" stroke-opacity=".5" stroke-width="2.4" stroke-dasharray="1.4 5.2"/>
    <circle cx="{cx}" cy="{cy}" r="82" fill="#0c0a09" stroke="#050404"/>{grooves}{bands}
  </g>
  <path d="M{cx} {cy} L{cx - 50} {cy - 64} A82 82 0 0 1 {cx - 14} {cy - 81} Z" fill="#fff" opacity=".07"/>
  <path d="M{cx} {cy} L{cx + 60} {cy + 56} A82 82 0 0 1 {cx + 30} {cy + 76} Z" fill="#fff" opacity=".05"/>
  <g>{rot}
    <circle cx="{cx}" cy="{cy}" r="30" fill="url(#lab)"/><circle cx="{cx}" cy="{cy}" r="30" fill="url(#labhi)"/>
    <circle cx="{cx}" cy="{cy}" r="30" fill="none" stroke="#fff" stroke-opacity=".15"/>
    <text x="{cx}" y="{cy - 11}" text-anchor="middle" fill="#fff" font-size="{size}" {font} letter-spacing="1">{_xml(mark)}</text>
    <text x="{cx}" y="{cy + 20}" text-anchor="middle" fill="#fff" fill-opacity=".85" font-size="5.2" font-family="sans-serif" font-weight="700" letter-spacing="1.2">SIDE A · 33⅓</text>
  </g>
  <circle cx="{cx}" cy="{cy}" r="3.6" fill="#cfc6bc" stroke="#5a5048" stroke-width=".8"/>{arm}
</svg>"""


# ------------------------------------------------------------------ 지금 재생 중 (모든 페이지 공통 · 백그라운드 재생)
def set_now_playing(item_id: str, index: int) -> None:
    st.session_state.now_playing = {"item_id": item_id, "index": index}


def _np_tracks() -> tuple[dict | None, list[dict]]:
    from crate.data_prep.previews import PreviewSource

    np_ = st.session_state.get("now_playing")
    data = PreviewSource().cached(np_["item_id"]) if np_ else None
    return np_, (data or {}).get("tracks", [])


def next_track() -> None:
    np_, tracks = _np_tracks()
    if np_ and np_["index"] + 1 < len(tracks):
        np_["index"] += 1
    else:
        st.session_state.now_playing = None


def stop_playing() -> None:
    st.session_state.now_playing = None


def now_playing_panel() -> bool:
    """사이드바 맨 위의 미니 플레이어. 메인 스크립트에서 그려 모든 페이지에서 같은 자리에 있으므로
    페이지를 옮겨도 오디오 요소가 유지되어 재생이 이어진다. '앨범 열기'를 누르면 True."""
    np_, tracks = _np_tracks()
    if not np_ or not tracks:
        return False
    item = domain.items_by_id().get(np_["item_id"])
    t = tracks[min(np_["index"], len(tracks) - 1)]
    with st.container(border=True, gap="small"):
        st.caption(":material/graphic_eq: 지금 재생 중 · 30초 미리듣기")
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            url = domain.cover_url(item, 250) if item else None
            if url and domain.cover_available(item):
                st.image(url, width=44)
            st.markdown(f"**{md_escape(t['title'])}**  \n:gray[{md_escape(item['title'] if item else '')}]")
        st.audio(t["preview_url"], format="audio/mp4", autoplay=True)
        with st.container(horizontal=True, gap="small"):
            st.button("다음 곡", icon=":material/skip_next:", key="np_next", on_click=next_track, type="tertiary")
            st.button("정지", icon=":material/stop:", key="np_stop", on_click=stop_playing, type="tertiary")
            return st.button("앨범", icon=":material/album:", key="np_open", type="tertiary")


def album_art(item: dict, size: int = 500) -> None:
    """실제 커버가 있으면 커버, 없으면 앨범 색 레코드 그림. 커버 유무는 collect_covers 결과를 읽기만 한다(화면을 막지 않음)."""
    url = domain.cover_url(item, size)
    if url and domain.cover_available(item):
        st.image(url, width="stretch")
    else:
        st.image(turntable_svg(item["id"], initials(item["title"]), spinning=False, deck=False), width="stretch")


def _xml(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def md_escape(text: str) -> str:
    """제목 · 이름을 마크다운에 넣을 때. '$'(A$AP 등)는 수식으로, '*' '_' 는 강조로 해석되지 않게 한다."""
    return re.sub(r"([\\`*_\[\]$<>#|~])", r"\\\1", text or "")


def _tooltip(e: dict) -> str:
    """근거 1건 → 링크 툴팁 문구 (마우스를 올리면 브라우저가 보여준다). 따옴표 · 줄바꿈은 걷어낸다."""
    body = re.sub(r"\s+", " ", re.sub(r"^\[[^\]]*\]\n", "", e["content"])).strip()
    head = f"[{e['source_label']}] {e['title']}" + (f" > {e['section']}" if e.get("section") else "")
    text = f"{head} — {body[:260]}{'…' if len(body) > 260 else ''}"
    return text.replace('"', "'").replace("\\", "/").replace("[", "(").replace("]", ")")


def with_cite_badges(answer: str, evidence: list[dict] | None = None) -> str:
    """본문의 [근거 3] 표기를 주황색 배지로 바꾼다. 근거를 알면 배지를 원문 링크로 만들고
    링크 툴팁에 출처 · 제목 · 본문 일부를 넣어, 마우스를 올리면 근거가 바로 보이게 한다."""
    by_n = {e["n"]: e for e in evidence or []}

    def badge(n: str) -> str:
        e = by_n.get(int(n))
        if e and e.get("url"):
            return f':orange-badge[[근거 {n}]({e["url"]} "{_tooltip(e)}")]'
        return f":orange-badge[근거 {n}]"

    def repl(m: re.Match) -> str:
        return " ".join(badge(p.strip()) for p in re.split(r"[,，]", m.group(1)))

    return CITE_RE.sub(repl, answer.replace("$", "\\$"))


CLAIM_COLOR = {"partial": "orange", "unsupported": "red"}


def mark_weak_claims(answer: str, verify: dict | None) -> tuple[str, int]:
    """근거 검증에서 '부분' · '근거 약함'으로 나온 문장을 본문에서 찾아 색 글씨로 바꾼다 (지지 문장은 그대로).
    판정 문장은 원문에서 근거 표기를 뺀 글이므로 원문에 그대로 있을 때만 바꾼다. (바꾼 본문, 표시한 문장 수)"""
    n = 0
    for c in (verify or {}).get("claims", []):
        color = CLAIM_COLOR.get(c["verdict"])
        text = c["text"].strip()
        if not color or len(text) < 8 or "[" in text or "]" in text or text not in answer:
            continue
        answer = answer.replace(text, f":{color}[{text}]", 1)
        n += 1
    return answer, n


def source_badge(source_type: str, label: str) -> str:
    color, icon = SOURCE_STYLE.get(source_type, ("gray", ":material/description:"))
    return f":{color}-badge[{icon} {label}]"


# ------------------------------------------------------------------ 앨범
def album_header(item: dict) -> None:
    st.title(md_escape(item["title"]))
    meta = [", ".join(item["artists"]), str(item.get("year") or "")]
    if item.get("labels"):
        meta.append(item["labels"][0])
    meta.append(item.get("album_type", "album"))
    st.caption(" · ".join(md_escape(m) for m in meta if m))
    genres = item.get("genres_ko") or item.get("genres") or []
    if genres:
        st.markdown(" ".join(f":gray-badge[{md_escape(g)}]" for g in genres[:6]))


def album_card_sidebar(item: dict, collected: list[dict]) -> None:
    with st.container(border=True):
        st.markdown(f"**{md_escape(item['title'])}**")
        st.caption(f"{md_escape(', '.join(item['artists']))} · {item.get('year')}")
        if item.get("producers"):
            st.caption(":material/tune: 프로듀서 · " + md_escape(", ".join(item["producers"][:6])))
        links = []
        if item["urls"].get("wiki_ko"):
            links.append(f"[위키백과(한)]({item['urls']['wiki_ko']})")
        links.append(f"[위키백과(영)]({item['urls']['wiki_en']})")
        links.append(f"[Wikidata]({item['urls']['wikidata']})")
        st.markdown(":material/link: " + " · ".join(links))
    with st.expander(f"수집된 문서 {len(collected)}건", icon=":material/library_books:"):
        if not collected:
            st.caption("아직 없습니다. 첫 질문을 하면 앨범 문서부터 수집합니다.")
        for d in collected:
            badges = [source_badge(d.get("source_type", "wikipedia"), SOURCE_NAMES.get(d.get("source_type"), "위키백과"))]
            if d.get("lang"):
                badges.append(f":gray-badge[{LANG_LABEL.get(d['lang'], d['lang'])}]")
            if d.get("own"):
                badges.append(":orange-badge[앨범 문서]")
            st.markdown(f"[{md_escape(d['title'])}]({d['url']})")
            st.markdown(" ".join(badges))
            st.caption(f"청크 {d['chunks']}개 · 검색어: {md_escape(d['query'])}")


def album_tile(item: dict, reason: str | None = None) -> None:
    """디깅 결과 · 추천 카드의 본문."""
    url = domain.cover_url(item, 250)
    if url and domain.cover_available(item):
        st.image(url, width=120)
    st.subheader(md_escape(item["title"]))
    st.caption(f"{md_escape(', '.join(item['artists']))} · {item.get('year')}")
    genres = item.get("genres_ko") or item.get("genres") or []
    if genres:
        st.markdown(" ".join(f":gray-badge[{md_escape(g)}]" for g in genres[:3]))
    if reason:
        st.markdown(f":material/check_circle: {md_escape(reason)}")


# ------------------------------------------------------------------ 답변
def render_result(result: dict) -> None:
    """서비스 ask() 결과 1건: (이어지는 질문 해석) → 판정 배지 → 본문 → 근거 목록 → 수집 과정."""
    if standalone := (result.get("retrieval") or {}).get("standalone"):
        st.caption(f":material/subdirectory_arrow_right: 이전 대화를 이어서 **{md_escape(standalone)}** 로 이해하고 답했습니다")
    if result.get("verdict"):
        color, icon = VERDICT_STYLE.get(result["verdict"], ("gray", ":material/help:"))
        st.badge(f"판정 · {result['verdict']}", icon=icon, color=color)

    body, marked = mark_weak_claims(result["answer"], result.get("verify"))
    st.markdown(with_cite_badges(body, result.get("evidence")))
    if marked:
        st.caption(":orange[주황 글씨]는 근거가 일부만 뒷받침하는 문장, :red[빨강 글씨]는 근거가 약한 문장입니다 (아래 '근거 검증'에서 이유 확인).")

    if result["no_citation"]:
        st.warning("이 답변에는 인용된 근거가 없습니다. 수집한 문서에서 확인된 내용이 아닐 수 있습니다.",
                   icon=":material/report:")
    else:
        render_evidence(result["cited"])

    render_process(result)


def render_evidence(cited: list[dict]) -> None:
    with st.expander(f"답변에 사용한 근거 {len(cited)}건", icon=":material/verified:"):
        for e in cited:
            with st.container(border=True, gap="small"):
                head = f":orange-badge[근거 {e['n']}] {source_badge(e['source_type'], e['source_label'])} **{md_escape(e['title'])}**"
                st.markdown(head)
                where = [md_escape(e["section"])] if e.get("section") else []
                if e.get("lang"):
                    where.append(LANG_LABEL.get(e["lang"], e["lang"]))
                if e.get("url"):
                    where.append(f"[원문 보기]({e['url']})")
                st.caption(" · ".join(where))
                body = re.sub(r"^\[[^\]]*\]\n", "", e["content"]).strip()
                st.caption(md_escape(body[:360] + ("…" if len(body) > 360 else "")))


def render_process(result: dict) -> None:
    """수집 · 검색 과정 요약. 검증(4.2)에서 어떤 문서를 색인 · 폐기했는지 보여주는 용도."""
    c = result["collect"]
    with st.expander("근거를 찾은 과정", icon=":material/account_tree:"):
        if c["queries"]:
            st.markdown("**검색어** " + " ".join(
                f":{'gray' if q in c['skipped_queries'] else 'blue'}-badge[{md_escape(q['query'])} · {q['lang']}]" for q in c["queries"]
            ))
            if c["skipped_queries"]:
                st.caption(f"회색 검색어 {len(c['skipped_queries'])}개는 이미 수집해 다시 수집하지 않았습니다.")
        else:
            st.caption("추가 검색어 없이 앨범 문서만 사용했습니다.")
        if c["indexed"]:
            st.markdown("**새로 색인한 문서**")
            for d in c["indexed"]:
                st_type = d.get("source_type", "wikipedia")
                tag = " :orange-badge[앨범 문서]" if d["own"] else ""
                st.markdown(f"- {source_badge(st_type, SOURCE_NAMES.get(st_type, st_type))} "
                            f"[{md_escape(d['title'])}]({d['url']}) · 청크 {d['chunks']}개{tag}")
        if c["candidates"]:
            st.caption(f"검색 후보 {len(c['candidates'])}건 중 {len(c['selected'])}건 선별 · {len(c['discarded'])}건 제외")
            if c["discarded"]:
                st.caption("제외: " + md_escape(", ".join(d["title"] for d in c["discarded"][:10])))
        for note in c.get("notes", []):
            st.caption(f":material/info: {md_escape(note)}")
        r, t = result["retrieval"], result["timing"]
        st.caption(
            f"검색 방식 {'MMR' if r['search_type'] == 'mmr' else '유사도'} · Top-k {r['top_k']} · "
            f"검색된 근거 {len(result['evidence'])}건 중 {len(result['cited'])}건 인용 · "
            f"수집 {t['collect']}초 / 전체 {t['total']}초"
        )


def summary_label(result: dict) -> str:
    """st.status 완료 라벨."""
    if result.get("cached"):
        return f"저장된 답변 재사용 · 근거 {len(result['cited'])}건 인용 · {result['timing']['total']}초"
    new = sum(1 for d in result["collect"]["indexed"])
    head = (f"문서 {new}건 새로 수집" if new else f"이미 수집된 문서 {result['collected_docs']}건 사용"
            if result["collected_docs"] else "색인된 문서에서 검색")
    return f"{head} · 근거 {len(result['cited'])}건 인용 · {result['timing']['total']}초"


def blocking_notice(issue: dict) -> None:
    icon = {"no_key": ":material/key_off:", "no_index": ":material/database:", "no_items": ":material/inventory_2:",
            "no_db": ":material/cloud_off:"}.get(issue["kind"], ":material/error:")
    with st.container(border=True):
        st.markdown(f"{icon} **{issue['message']}**")
        if issue.get("command"):
            st.code(issue["command"], language="bash")
        if issue["kind"] == "no_key":
            st.code("cp .env.example .env   # OPENAI_API_KEY, OPENAI_BASE_URL 입력", language="bash")


def disclaimer() -> None:
    if domain.DISCLAIMER:
        st.caption(f":material/health_and_safety: {domain.DISCLAIMER}")


# ------------------------------------------------------------------ 샘플 계보
def _dot_label(text: str, limit: int = 34) -> str:
    text = text if len(text) <= limit else text[: limit - 1] + "…"
    return text.replace("\\", "\\\\").replace('"', '\\"')


def lineage_dot(data: dict) -> str:
    """수록곡 → 샘플 원곡 그래프 (Graphviz DOT). 크레이트의 다른 앨범도 쓴 원곡은 주황 테두리."""
    lines = [
        "digraph G {", 'rankdir=LR; bgcolor="transparent"; nodesep=0.18; ranksep=0.9;',
        'node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=11, color="#2e2a26", '
        'fillcolor="#1a1816", fontcolor="#f2ede6", margin="0.14,0.06"];',
        'edge [color="#7a3a1c", arrowsize=0.6];',
    ]
    seen = set()
    # 앨범 → 수록곡(순서대로) → 원곡. ordering=out 이라 앨범에서 나가는 간선 순서대로 트랙이 위에서부터 놓인다
    album = domain.items_by_id().get(data["item_id"], {})
    lines.append('ordering=out;')
    lines.append(f'"album" [label="{_dot_label(album.get("title", ""), 24)}", shape=box, fillcolor="#d9480f", '
                 f'color="#d9480f", fontcolor="#ffffff", fontsize=12];')
    for t in data["tracks"]:
        if not t["samples"]:
            continue
        tid = f"t{t['number']}"
        lines.append(f'"album" -> "{tid}" [color="#5c2a14"];')
        lines.append(f'"{tid}" [label="{_dot_label(t["number"] + ". " + t["title"])}", fillcolor="#2a1a12", color="#d9480f"];')
        for s in t["samples"]:
            oid = "o" + str(abs(hash(s["key"])))
            if oid not in seen:
                seen.add(oid)
                shared = f"\n크레이트 {s['shared_total']}장도 사용" if s["shared_total"] else ""
                border = ', color="#ff9a5a", penwidth=1.6' if s["shared_total"] else ""
                lines.append(f'"{oid}" [label="{_dot_label(s["title"])}\n{_dot_label(s["artist"], 30)}{shared}"{border}];')
            lines.append(f'"{tid}" -> "{oid}";')
    lines.append("}")
    return "\n".join(lines)


def lineage_section(item_id: str, ask, open_album) -> None:
    """앨범 화면의 '샘플 계보' 펼침. ask(prompt) 는 그 샘플 질문을 바로 보내고, open_album(id) 은 다른 앨범을 연다."""
    from crate.service import samples

    data = samples.lineage(item_id)
    if not data or not data["stats"]["samples"]:
        return
    st_ = data["stats"]
    with st.expander(f"샘플 계보 · 수록곡 {st_['tracks_with_samples']}곡이 원곡 {st_['samples']}곡을 샘플링",
                     icon=":material/graph_3:"):
        st.caption(f"그중 {st_['shared']}곡은 크레이트의 다른 앨범도 샘플링했습니다(주황 테두리). "
                   f"샘플 관계: MusicBrainz (CC0) · [원문 보기]({data['source_url']})")
        st.graphviz_chart(lineage_dot(data), width="stretch")
        by_id = domain.items_by_id()
        pairs = [(t, smp) for t in data["tracks"] for smp in t["samples"]]
        pairs.sort(key=lambda p: -p[1]["shared_total"])   # 다른 앨범도 쓴 원곡부터
        pick = st.selectbox(
            "샘플 골라 보기", range(len(pairs)), key=f"lin_pick_{item_id}",
            format_func=lambda i: (f"{pairs[i][1]['title']} · {pairs[i][1]['artist']} ← {pairs[i][0]['title']}"
                                   + (f"  (크레이트 {pairs[i][1]['shared_total']}장도 사용)" if pairs[i][1]["shared_total"] else "")),
        )
        t, smp = pairs[pick]
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            st.button("이 샘플에 대해 질문", icon=":material/forum:", type="primary", key=f"lin_ask_{item_id}",
                      on_click=ask, args=(f"“{t['title']}”은 {smp['artist']}의 “{smp['title']}”을 어떻게 샘플링했어?",))
            for u in smp["shared"]:
                other = by_id.get(u["item_id"])
                if other:
                    st.button(f"{other['title']} — {', '.join(other['artists'])}", key=f"lin_open_{item_id}_{u['item_id']}",
                              help=f"이 앨범의 “{u['track']}”도 같은 원곡을 샘플링했습니다", icon=":material/album:",
                              type="tertiary", on_click=open_album, args=(u["item_id"],))


REC_ICON = {"producer": ":material/person:", "sample": ":material/album:", "style": ":material/sell:", "era": ":material/schedule:"}


def recs_section(item_id: str, open_album) -> None:
    """앨범 화면의 '이 앨범이 좋았다면' 펼침: 같은 프로듀서 · 샘플 원곡 · 스타일로 고른 앨범과 그 이유."""
    from crate.service import recommend

    rows = recommend.recommend(item_id)
    if not rows:
        return
    by_id = domain.items_by_id()
    with st.expander(f"이 앨범이 좋았다면 · {len(rows)}장", icon=":material/library_music:"):
        st.caption("같은 프로듀서 · 같은 샘플 원곡 · 같은 스타일로 골랐습니다. 출처: Wikidata · MusicBrainz")
        cols = st.columns(len(rows))
        for col, r in zip(cols, rows):
            it = by_id[r["item_id"]]
            with col:
                album_art(it)
                st.button(it["title"], key=f"rec_{item_id}_{it['id']}", type="tertiary", on_click=open_album, args=(it["id"],),
                          help="이 앨범 열기")
                st.caption(f"{md_escape(', '.join(it['artists']))} · {it.get('year') or '?'}")
                for x in r["reasons"]:
                    st.caption(f"{REC_ICON.get(x['kind'], '')} {md_escape(x['text'])}", help=f"출처: {x['source']}")


# ------------------------------------------------------------------ 근거 검증
VERIFY_STYLE = {"supported": ("green", ":material/check_circle:", "지지"),
                "partial": ("orange", ":material/remove_circle:", "부분"),
                "unsupported": ("red", ":material/error:", "근거 약함")}


def _run_verify(result: dict) -> None:
    from crate.service import rag_service as svc

    result["verify"] = svc.verify_answer(result["answer"], result.get("cited") or [])


def verify_section(result: dict, key: str) -> None:
    """답변 아래 '근거 검증': 누르면 문장마다 인용 근거가 실제로 뒷받침하는지 판정해 보여준다 (필요할 때만 호출)."""
    if not result.get("cited"):
        return
    v = result.get("verify")
    if v is None:
        st.button("근거 검증하기", icon=":material/rule:", type="tertiary", key=key, on_click=_run_verify, args=(result,),
                  help="답변의 문장마다, 인용한 근거 원문이 그 내용을 실제로 뒷받침하는지 한 번 더 확인합니다")
        return
    s = v["summary"]
    if not v["claims"]:
        st.caption(":material/rule: 검증할 문장이 없습니다.")
        return
    with st.expander(f"근거 검증 · 지지 {s['supported']} · 부분 {s['partial']} · 근거 약함 {s['unsupported']}",
                     icon=":material/rule:"):
        for c in v["claims"]:
            color, icon, label = VERIFY_STYLE[c["verdict"]]
            st.markdown(f":{color}-badge[{icon} {label}] " + " ".join(f"`근거 {n}`" for n in c["cited"])
                        + f"  \n{md_escape(c['text'])}  \n:gray[{md_escape(c['reason'])}]")


# ------------------------------------------------------------------ 인물 · 샘플 원곡 대화 (앨범 대화와 같은 기능)
def _ask_subject_followup(state_key: str, question: str) -> None:
    st.session_state[state_key] = question


def _retry_subject(subject_id: str, state_key: str) -> None:
    turns = st.session_state.subject_chats[subject_id]
    if turns and turns[-1].get("error"):
        st.session_state[state_key] = turns.pop()["question"]


def subject_chat(subject_id: str, mode: str, suggestions: list[str], placeholder: str) -> None:
    """인물("E:<QID>") · 샘플 원곡("S:<키>") 대화. 여러 번 이어 묻기 · 근거 배지(마우스를 올리면 원문) ·
    근거 검증 · 이어서 물어보기 칩을 앨범 대화와 같은 방식으로 제공한다."""
    from crate.service import rag_service as svc

    chats = st.session_state.setdefault("subject_chats", {})
    turns = chats.setdefault(subject_id, [])
    pending_key = f"pending_{subject_id}"

    for i, t in enumerate(turns):
        with st.chat_message("user", avatar=":material/person:"):
            st.markdown(md_escape(t["question"]))
        with st.chat_message("assistant", avatar=":material/forum:"):
            if t.get("error"):
                st.error(t["error"], icon=":material/error:")
                if i == len(turns) - 1:
                    st.button("다시 시도", icon=":material/refresh:", key=f"sretry_{subject_id}", on_click=_retry_subject,
                              args=(subject_id, pending_key))
                continue
            st.caption(f":material/check: {summary_label(t['result'])}")
            render_result(t["result"])
            verify_section(t["result"], f"svf_{subject_id}_{i}")
            if i == len(turns) - 1 and t["result"].get("followups"):
                st.caption(":material/subdirectory_arrow_right: 이어서 물어보기")
                with st.container(horizontal=True, gap="small"):
                    for j, q in enumerate(t["result"]["followups"]):
                        st.button(q, key=f"sfu_{subject_id}_{i}_{j}", on_click=_ask_subject_followup, args=(pending_key, q))

    choice = None
    if not turns:
        choice = st.pills("예시 질문", suggestions, key=f"sug_{subject_id}", label_visibility="collapsed")
    prompt = st.chat_input("이어서 물어보세요" if turns else placeholder, max_chars=500) or choice \
        or st.session_state.pop(pending_key, None)
    if not prompt:
        return
    history = [m for t in turns if t.get("result") for m in
               ({"role": "user", "text": t["question"]}, {"role": "assistant", "text": t["result"]["answer"][:1500]})][-6:]
    with st.chat_message("user", avatar=":material/person:"):
        st.markdown(md_escape(prompt))
    with st.chat_message("assistant", avatar=":material/forum:"):
        with st.status("근거를 모으는 중", expanded=False) as box:
            try:
                result = svc.ask(subject_id, prompt, mode=mode, progress=lambda m: box.update(label=m), history=history)
                box.update(label=summary_label(result), state="complete")
            except Exception as exc:  # 안내 문구만 (NF2004)
                turns.append({"question": prompt, "error": svc.user_message(exc)})
                box.update(label="처리하지 못했습니다", state="error")
                st.rerun()
        result["followups"] = svc.followups(subject_id, (result.get("retrieval") or {}).get("standalone") or prompt,
                                            result["answer"], [e["title"] for e in result["cited"]])
        turns.append({"question": prompt, "result": result})
    st.rerun()
