"""컬렉션 현황: 색인 상태 · 수집 문서 · 검색 설정 · 파이프라인 구조 · 데이터 출처 (검증 · NF2007)."""
from collections import Counter

import altair as alt
import pandas as pd
import streamlit as st

from crate.collect import pipeline
from crate.core import llm
from crate.core.config import ROOT, settings
from crate.data_prep import domain
from crate.rag import graph
from crate.service import rag_service as svc

st.set_page_config(layout="wide")

BAR = "#e0672a"      # 단일 계열 막대 색 (어두운 배경 대비 검증 통과)
GRID = "#2e2a26"     # 표면에서 한 단계 떨어진 회색, 1px 실선
MUTED = "#a8a29e"    # 축 · 라벨은 데이터 색이 아닌 텍스트 톤

items = domain.load_items()
status = svc.system_status()
log = pipeline.collect_log().data


@st.cache_data(ttl=600)
def album_frames(n_items: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    its = domain.load_items()
    decades = Counter(f"{it['year'] // 10 * 10}년대" for it in its if it.get("year"))
    genres = Counter(g for it in its for g in (it.get("genres_ko") or it.get("genres") or []))
    d = pd.DataFrame(sorted(decades.items()), columns=["연대", "앨범 수"])
    g = pd.DataFrame(genres.most_common(10), columns=["장르", "앨범 수"])
    return d, g


def bar_chart(df: pd.DataFrame, cat: str, val: str, horizontal: bool) -> alt.Chart:
    axis = dict(labelColor=MUTED, titleColor=MUTED, domain=False, ticks=False, labelFont="IBM Plex Sans KR")
    grid_axis = dict(**axis, gridColor=GRID, gridWidth=1, tickCount=4)
    if horizontal:
        enc = dict(
            y=alt.Y(f"{cat}:N", sort="-x", title=None, axis=alt.Axis(**axis, labelLimit=160)),
            x=alt.X(f"{val}:Q", title=None, axis=alt.Axis(**grid_axis)),
        )
        mark = alt.Chart(df).mark_bar(color=BAR, size=18, cornerRadiusTopRight=4, cornerRadiusBottomRight=4)
    else:
        enc = dict(
            x=alt.X(f"{cat}:O", title=None, axis=alt.Axis(**axis, labelAngle=0)),
            y=alt.Y(f"{val}:Q", title=None, axis=alt.Axis(**grid_axis)),
        )
        mark = alt.Chart(df).mark_bar(color=BAR, size=24, cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
    return (
        mark.encode(**enc, tooltip=[alt.Tooltip(f"{cat}:N"), alt.Tooltip(f"{val}:Q")])
        .properties(height=280)
        .configure_view(strokeWidth=0)
        .configure(background="transparent")
    )


st.title("컬렉션 현황")
st.caption("색인 상태와 지금까지 수집한 문서, 현재 검색 설정, 데이터 출처를 한눈에 봅니다.")

# ------------------------------------------------------------------ 지표
albums_with_docs = sum(1 for k, v in log.items() if v.get("docs") and not k.startswith((domain.ENTITY_PREFIX, domain.SAMPLE_PREFIX)))
entities_with_docs = sum(1 for k, v in log.items() if v.get("docs") and k.startswith(domain.ENTITY_PREFIX))
docs_total = sum(len(v.get("docs", {})) for v in log.values())
with st.container(horizontal=True):
    st.metric("앨범 메타데이터 색인", f"{status['meta_indexed']} / {status['items']}", border=True,
              icon=":material/album:", help="메타데이터 컬렉션의 청크 수 / 수집한 앨범 수. 항목당 1청크라 같아야 정상입니다.")
    st.metric("외부 문서 청크", f"{status['doc_chunks']:,}", border=True, icon=":material/segment:")
    st.metric("수집한 문서", f"{docs_total:,}", border=True, icon=":material/library_books:")
    st.metric("문서를 모은 앨범", f"{albums_with_docs}", border=True, icon=":material/forum:")
    st.metric("문서를 모은 아티스트 · 프로듀서", f"{entities_with_docs}", border=True, icon=":material/person:",
              help="앨범 아티스트 전원과 2장 이상에 참여한 프로듀서의 위키 문서. 그 인물이 참여한 앨범 질문에서 함께 검색됩니다.")

# ------------------------------------------------------------------ 수집 작업 · 출처별 구성 (5초마다 새로 고침)
@st.fragment(run_every=5)
def live_section() -> None:
    from crate.service.collection_stats import collection_stats

    d = collection_stats(recent=0)
    status_label = {"running": "진행 중", "done": "완료", "failed": "실패", "stalled": "멈춤"}
    with st.container(border=True):
        st.markdown("**수집 작업** :gray-badge[5초마다 새로 고침]")
        if not d["jobs"]:
            st.caption("기록된 수집 작업이 없습니다. `python -m crate.collect.bulk_ingest` 를 실행하면 여기서 진행 상황을 볼 수 있습니다.")
        for j in d["jobs"]:
            pct = j["done"] / j["total"] if j["total"] else 0
            eta = f" · 남은 시간 약 {round((j['eta_sec'] or 0) / 60)}분 · 분당 {j['rate_per_min']}건" if j["status"] == "running" else ""
            counts = " · ".join(f"{k} +{v:,}" for k, v in (j.get("counts") or {}).items())
            st.progress(pct, text=f"{j['label']} — {status_label.get(j['status'], j['status'])} {j['done']:,}/{j['total']:,}{eta}")
            st.caption(" · ".join(x for x in [counts, f"오류 {j['errors']}" if j["errors"] else "", f"마지막: {j['current']}"] if x))
    src = pd.DataFrame(d["sources"]).rename(columns={"source": "출처", "chunks": "청크", "documents": "문서"})
    with st.container(border=True):
        st.markdown("**출처별 근거 구성**")
        st.caption(f"앨범 자체 문서(위키 한 · 영 + MusicBrainz 중 있는 것) 수집을 마친 앨범 {d['totals']['albums_full_docs']}/{d['totals']['albums']}장 · "
                   f"미리듣기 {d['totals']['previews_available']}/{d['totals']['previews_checked']}장(확인한 앨범 중) · 실제 커버 {d['totals']['covers_available']}장")
        st.altair_chart(bar_chart(src, "출처", "청크", horizontal=True))


live_section()

# ------------------------------------------------------------------ 컬렉션 구성
decades_df, genres_df = album_frames(len(items))
left, right = st.columns(2)
with left.container(border=True, height="stretch"):
    st.markdown("**연대별 앨범 수**")
    st.altair_chart(bar_chart(decades_df, "연대", "앨범 수", horizontal=False))
with right.container(border=True, height="stretch"):
    st.markdown("**장르 상위 10개**")
    st.caption("앨범 한 장에 장르가 여러 개 달릴 수 있습니다.")
    st.altair_chart(bar_chart(genres_df, "장르", "앨범 수", horizontal=True))
with st.expander("차트 데이터를 표로 보기", icon=":material/table_chart:"):
    c1, c2 = st.columns(2)
    c1.dataframe(decades_df, hide_index=True)
    c2.dataframe(genres_df, hide_index=True)

# ------------------------------------------------------------------ 수집 문서
st.subheader("수집한 문서")
by_id = domain.items_by_id()
rows = [
    {
        "앨범": by_id[item_id]["title"] if item_id in by_id else item_id,
        "문서": d["title"],
        "출처": {"wikipedia": "위키백과", "musicbrainz": "MusicBrainz"}.get(d.get("source_type"), d.get("source_type")),
        "언어": d["lang"] or "-",
        "구분": "앨범 문서" if d.get("own") else "검색 수집",
        "검색어": d["query"],
        "청크": d["chunks"],
        "청크 설정": f"{d['chunk_size']}/{d['chunk_overlap']}",
        "원문": d["url"],
        "색인 시각": d["indexed_at"],
    }
    for item_id, v in log.items() for d in v.get("docs", {}).values()
]
if rows:
    st.dataframe(
        pd.DataFrame(rows).sort_values("색인 시각", ascending=False),
        hide_index=True,
        column_config={
            "원문": st.column_config.LinkColumn("원문", display_text="열기"),
            "청크": st.column_config.NumberColumn("청크", format="%d"),
            "색인 시각": st.column_config.DatetimeColumn("색인 시각", format="YYYY-MM-DD HH:mm"),
        },
    )
else:
    st.caption("아직 수집한 문서가 없습니다. 아카이브에서 앨범을 골라 질문하면 여기에 쌓입니다.")

# ------------------------------------------------------------------ 설정 · 구조
left, right = st.columns(2)
with left.container(border=True, height="stretch"):
    st.markdown("**현재 설정** :gray-badge[config/settings.json]")
    s = settings()
    st.dataframe(
        pd.DataFrame([
            ("임베딩 모델", s["llm"]["embedding_model"]),
            ("검색어 추출 · 선별 모델", f"{llm.model_name('query')} / {llm.model_name('select')}"),
            ("답변 생성 모델", llm.model_name("answer")),
            ("청크 크기 / 중복", f"{s['chunking']['chunk_size']} / {s['chunking']['chunk_overlap']}자"),
            ("근거 수 (Top-k)", f"메타데이터 1 + 외부 문서 {s['retrieval']['top_k']}"),
            ("검색 방식", "MMR" if s["retrieval"]["search_type"] == "mmr" else "유사도"),
            ("MMR 후보 / λ", f"{s['retrieval']['mmr_fetch_k']} / {s['retrieval']['mmr_lambda']}"),
            ("검색어 · 후보 · 선별 상한", f"{s['collect']['max_queries']} · {s['collect']['candidates_per_query']} · {s['collect']['max_select']}"),
        ], columns=["항목", "값"]),
        hide_index=True,
    )
with right.container(border=True, height="stretch"):
    st.markdown("**RAG 파이프라인** :gray-badge[LangGraph]")
    mermaid = graph.build_graph().get_graph().draw_mermaid()
    st.mermaid_chart(mermaid.split("---", 2)[-1] if mermaid.startswith("---") else mermaid)
    st.caption("문서 수집(프롬프트 1 · 2)은 그래프 앞 단계에서 진행 상태를 보여주며 실행하고, 그래프는 검색과 생성 두 노드만 가집니다.")

# ------------------------------------------------------------------ 출처
with st.expander("데이터 출처와 이용 조건", icon=":material/gavel:"):
    st.markdown((ROOT / "data" / "SOURCES.md").read_text(encoding="utf-8"))
