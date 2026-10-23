"""셀프 · 상호 체크리스트(3일차) 증빙: 명령으로 확인할 수 있는 항목을 직접 실행하고 결과를 docs/checklist/ 에 남긴다.

화면으로 확인하는 항목(대화 분리 · 진행 상태 · 안내 · 근거 표시 등)은 docs/screenshots/ 의 캡처가 증빙이다.
실제 벡터 DB 와 LLM 을 쓰므로 Chroma 서버와 .env 키가 필요하다(약 5 ~ 10분). 키 · 연락처 값은 출력하지 않는다.

  python -m scripts.checklist_evidence            # 전체
  python -m scripts.checklist_evidence --only 2 5  # 일부 항목만
"""
import argparse
import io
import json
import os
import re
import subprocess
import sys
import time
import zipfile
from contextlib import redirect_stdout
from datetime import datetime
from pathlib import Path

from crate.core.config import ROOT

OUT = ROOT / "docs" / "checklist"
ALBUM = "Q847541"   # Illmatic


def header(no: int, req: str, title: str) -> str:
    return f"# 체크리스트 {no} · {req} — {title}\n# 실행: {datetime.now():%Y-%m-%d %H:%M} · python -m scripts.checklist_evidence --only {no}\n\n"


def c01() -> str:
    from crate.data_prep import domain
    from crate.vectorstore import store
    items = domain.load_items()
    n_meta = store.count("meta")
    sample = domain.items_by_id()[ALBUM]
    text = domain.item_text(sample)
    want = ["앨범", "아티스트", "발매", "장르", "레이블", "프로듀서"]
    out = [f"로드한 항목 수: {len(items)}", f"album_meta 컬렉션 청크 수: {n_meta}", f"일치: {'예' if n_meta == len(items) else '아니오'}", "",
           f"--- 항목 1건의 색인 텍스트 ({sample['title']}) ---", text, "",
           "들어 있어야 할 속성: " + ", ".join(f"{w} {'✓' if w in text else '✗'}" for w in want)]
    return "\n".join(out)


def c02() -> str:
    from crate.vectorstore import store
    lines = []
    for run in (1, 2):
        before = store.count("meta")
        t0 = time.perf_counter()
        r = subprocess.run([sys.executable, "-m", "crate.vectorstore.index_meta"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        after = store.count("meta")
        last = [l for l in r.stdout.splitlines() if "건 →" in l]
        lines.append(f"{run}회차 색인: {before}건 → {after}건 ({time.perf_counter() - t0:.0f}초) · 스크립트 출력: {last[-1] if last else r.stdout[-200:]}")
    lines.append("")
    lines.append("두 번 실행해도 청크 수가 늘지 않음: 청크 ID 가 Wikidata QID 로 고정되어 같은 ID 는 덮어쓰기(upsert)만 일어난다.")
    return "\n".join(lines)


COLLECT_ALBUM = "Q3090946"   # Funkdafied (Da Brat) — 덜 알려진 앨범이라 새 검색어가 수집될 가능성이 크다
QUESTION_NEW = "Funkdafied 를 낸 So So Def 레이블은 어떤 곳이고, Jermaine Dupri 는 어떤 프로듀서야?"
_first_collect = None   # 항목 3 의 결과를 항목 4 가 '1회차'로 쓴다 (같은 질문을 이어서 다시 묻는다)


def _collect(question: str):
    from crate.collect import pipeline
    from crate.data_prep import domain
    item = domain.items_by_id()[COLLECT_ALBUM]
    t0 = time.perf_counter()
    report = pipeline.collect_for_question(item, question)
    return report, time.perf_counter() - t0


def c03() -> str:
    global _first_collect
    report, sec = _first_collect = _collect(QUESTION_NEW)
    out = [f"앨범: Funkdafied (Da Brat) · 질문: {QUESTION_NEW}", "", "[프롬프트 1] 검색어 목록:"]
    out += [f"  - {q['query']} ({q['lang']})" + ("  ← 이미 수집해 건너뜀" if q in report.skipped_queries else "") for q in report.queries]
    out += [f"  영어 검색문: {report.rewrite_en}", f"  어휘 검색어: {', '.join(report.keywords) or '-'}", "",
            f"[프롬프트 2] 후보 {len(report.candidates)}건 → 선별 {len(report.selected)}건 · 버림 {len(report.discarded)}건", "  선별(색인 대상):"]
    out += [f"    + {d.get('title')} ({d.get('lang', '')}) — {d.get('reason', '')}" for d in report.selected] or ["    (없음)"]
    out += ["  버림:"] + ([f"    - {d.get('title')} ({d.get('lang', '')}) — {d.get('reason', '')}" for d in report.discarded] or ["    (없음)"])
    out += ["", "이번에 새로 색인한 문서:"] + ([f"    {d['title']} · 청크 {d['chunks']}개" + (" · 앨범 자체 문서" if d.get("own") else "") for d in report.indexed] or ["    (없음 — 이미 모두 수집됨)"])
    out += ["", f"수집 시간: {sec:.1f}초"]
    return "\n".join(out)


def c04() -> str:
    q = QUESTION_NEW
    r1, s1 = _first_collect or _collect(q)   # 항목 3 과 함께 실행하면 그 결과가 1회차
    r2, s2 = _collect(q)
    def line(n, r, s):
        return (f"{n}회차: 검색어 {len(r.queries)}개 중 이미 수집해 건너뜀 {len(r.skipped_queries)}개 · 위키 검색 후보 {len(r.candidates)}건 · "
                f"새로 색인 {len(r.indexed)}건 · {s:.1f}초")
    return "\n".join([f"앨범: Funkdafied · 질문: {q}", "", line(1, r1, s1), line(2, r2, s2), "",
                      "2회차는 같은 검색어를 수집 기록(chroma_db/collect_log.json)에서 찾아 위키 검색 · 본문 수집 · 색인을 건너뛴다(NF2002)."])


def _chunk_count() -> None:
    """(하위 프로세스용) 지금 설정의 청크 크기로 Illmatic 수집 문서를 임시 컬렉션에 색인하고 청크 수를 출력한다."""
    import chromadb
    from langchain_core.embeddings import DeterministicFakeEmbedding
    from crate.collect import pipeline
    from crate.collect.musicbrainz import MusicBrainzSource
    from crate.collect.reindex import _jobs
    from crate.collect.wikipedia import WikipediaSource
    from crate.core.config import settings
    sources = {"wikipedia": WikipediaSource(), "musicbrainz": MusicBrainzSource()}
    col = chromadb.EphemeralClient().get_or_create_collection("chk")
    emb = DeterministicFakeEmbedding(size=64)
    docs_n = 0
    for scope, doc_id, info, scope_title in _jobs():
        if scope["id"] != ALBUM:
            continue
        doc = sources[info.get("source_type", "wikipedia")].cached({**info, "doc_id": doc_id})
        if not doc:
            continue
        docs, ids, _ = pipeline.prepare_document(scope, doc, info["query"], info.get("own", False), scope_title)
        col.add(ids=ids, documents=[d.page_content for d in docs], embeddings=emb.embed_documents([d.page_content for d in docs]))
        docs_n += 1
    c = settings()["chunking"]
    print(json.dumps({"size": c["chunk_size"], "overlap": c["chunk_overlap"], "docs": docs_n, "chunks": col.count()}))


def c05() -> str:
    lines = ["대상: Illmatic 의 수집 문서 전부 (수집 캐시에서 읽어 임시 컬렉션에 색인 · 실제 DB 는 건드리지 않음)",
             "설정 변경: 실행할 때마다 settings.json 의 chunking 값을 환경변수 RAG_CHUNKING__CHUNK_SIZE / __CHUNK_OVERLAP 로 덮어쓴다(설정 파일을 고친 것과 같음).", ""]
    for size, overlap in ((1000, 200), (500, 100), (2000, 300)):
        env = {**os.environ, "RAG_CHUNKING__CHUNK_SIZE": str(size), "RAG_CHUNKING__CHUNK_OVERLAP": str(overlap), "PYTHONIOENCODING": "utf-8"}
        r = subprocess.run([sys.executable, "-m", "scripts.checklist_evidence", "--chunk-count"], cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8")
        d = json.loads(r.stdout.strip().splitlines()[-1])
        lines.append(f"chunk_size={d['size']} · chunk_overlap={d['overlap']} → 문서 {d['docs']}개 · 청크 {d['chunks']}개" + ("  (기본값)" if size == 1000 else ""))
    lines += ["", "설정값을 바꿔 다시 색인하면 청크 수가 달라진다. 수록곡 · 크레딧(MusicBrainz) 문서는 트랙 단위로 자르므로 길이 설정의 영향이 작다.",
              "실제 DB 를 새 설정으로 바꿀 때는 `python -m crate.collect.reindex --reset`."]
    return "\n".join(lines)


Q_SEARCH = "N.Y. State of Mind는 누가 프로듀싱했고 어떤 곡을 샘플링했어?"


def _ev_lines(ev) -> list[str]:
    return [f"  [근거 {e.n}] {e.source_label} · {e.title}" + (f" > {e.section}" if e.section else "") for e in ev]


def c06() -> str:
    from crate.rag.retrieve import retrieve
    out = [f"질문: {Q_SEARCH} (앨범 Illmatic)", ""]
    for k in (3, 8):
        ev = retrieve(ALBUM, Q_SEARCH, top_k=k)
        out += [f"Top-k = {k} → 근거 {len(ev)}건 (메타데이터 1 + 문서 {len(ev) - 1})"] + _ev_lines(ev) + [""]
    return "\n".join(out)


def c07() -> str:
    from crate.rag import graph
    g = graph.build_graph().get_graph()
    nodes = [n for n in g.nodes if not n.startswith("__")]
    return "\n".join([g.draw_mermaid(), f"노드: {nodes}", "정의: crate/rag/graph.py build_graph() — START → retrieve → generate → END"])


def _ask(question: str, item=ALBUM, mode="qa"):
    from crate.service import rag_service as svc
    t0 = time.perf_counter()
    r = svc.ask(item, question, mode, use_cache=False)
    return r, time.perf_counter() - t0


def c08() -> str:
    from crate.collect.pipeline import CITE_MARK
    r, _ = _ask(Q_SEARCH)
    nums = sorted({int(x) for m in CITE_MARK.finditer(r["answer"]) for x in re.findall(r"\d+", m.group(0))})
    shown = [e["n"] for e in r["cited"]]
    out = [f"질문: {Q_SEARCH}", "", "[답변]", r["answer"], "",
           f"본문의 근거 번호: {nums}", f"화면에 표시하는 근거(cited) 번호: {shown}", f"일치: {'예' if nums == sorted(shown) else '아니오'}", "",
           "표시되는 근거 목록 (출처 종류 구분):"]
    out += [f"  [근거 {e['n']}] {e['source_label']} ({e['source_type']}) · {e['title']} · {e['url']}" for e in r["cited"]]
    out += ["", "검색된 근거 전체 (라이너 노트 '검색된 근거' 탭 — 근거 1 은 항상 선택한 앨범의 메타데이터):"]
    out += [f"  [근거 {e['n']}] {e['source_label']} · {e['title']}" + (f" > {e['section']}" if e.get("section") else "") for e in r["evidence"]]
    return "\n".join(out)


def c09() -> str:
    q = "나스가 Illmatic 녹음 중 스튜디오에서 즐겨 먹은 음식은 뭐였어?"
    r, _ = _ask(q)
    return "\n".join([f"질문(문서에 없는 내용): {q}", "", "[답변]", r["answer"], "",
                      f"'확인되지 않' 표현: {'있음' if '확인되지 않' in r['answer'] else '없음'}",
                      f"인용된 근거 수: {len(r['cited'])} · no_citation: {r['no_citation']}",
                      "인용이 0건이면 웹은 답변 아래 노란 안내 “이 답변에는 인용된 근거가 없습니다…”, Streamlit 은 경고를 띄운다 "
                      "(apps/web/app.js renderMessage · apps/streamlit/components.py render_result, 캡처 09_not_in_docs.png)."])


def c11() -> str:
    from crate.data_prep import domain
    from crate.service import rag_service as svc
    cond = "1990년대에 나온 이스트코스트 힙합 앨범"
    res = svc.explore(cond)
    by_id = domain.items_by_id()
    out = [f"조건: {cond}", f"후보 {res['candidates']}건 → 제시 {len(res['picks'])}건 ({res['elapsed']}초)", "",
           "| 제시된 앨범 | 연도 | 장르 | 1990년대 | 이스트코스트 |", "|---|---|---|---|---|"]
    bad = 0
    for p in res["picks"]:
        it = by_id[p["item_id"]]
        y = it.get("year") or 0
        east = "east" in domain.item_tags(it)
        ok90 = 1990 <= y <= 1999
        bad += not (ok90 and east)
        out.append(f"| {it['title']} — {', '.join(it['artists'])} | {y} | {', '.join(it.get('genres', [])[:3])} | {'✓' if ok90 else '✗'} | {'✓' if east else '✗'} |")
    out += ["", f"조건과 맞지 않는 항목: {bad}건"]
    return "\n".join(out)


def c16() -> str:
    from crate.rag.retrieve import retrieve
    q = "이 앨범의 제작 배경과 평가를 알려줘"
    a = retrieve(ALBUM, q, top_k=8, search_type="similarity")
    b = retrieve(ALBUM, q, top_k=8, search_type="mmr")
    common = len({e.chunk_id for e in a} & {e.chunk_id for e in b})
    docs = lambda ev: len({e.title for e in ev})  # noqa: E731
    out = [f"질문: {q} (앨범 Illmatic) · Top-k 8", "", "| 순위 | 유사도 검색 | MMR |", "|---|---|---|"]
    for i in range(max(len(a), len(b))):
        cell = lambda ev: (f"{ev[i].title}" + (f" > {ev[i].section}" if ev[i].section else "")) if i < len(ev) else ""  # noqa: E731
        out.append(f"| {i + 1} | {cell(a)} | {cell(b)} |")
    out += ["", f"서로 다른 문서 수: 유사도 {docs(a)} · MMR {docs(b)} · 공통 청크 {common}/{len(a)}",
            "질문 6개 평균 비교: docs/eval/retrieval_comparison.md (python -m evaluation.compare_retrieval)"]
    return "\n".join(out)


def c20() -> str:
    q = "Illmatic 에서 Q-Tip 이 프로듀싱한 곡은 뭐야?"
    r1, s1 = _ask(q)
    r2, s2 = _ask(q)
    from crate.service import rag_service as svc
    svc.ask(ALBUM, q, "qa")            # 답변 캐시에 저장 (앞의 두 번은 캐시를 끄고 잰 것)
    t0 = time.perf_counter()
    r3 = svc.ask(ALBUM, q, "qa")        # 같은 질문 → 저장된 답변
    s3 = time.perf_counter() - t0
    return "\n".join([f"질문: {q}", "",
                      f"첫 질문 (검색어 추출 · 위키 검색 · 선별 포함): 전체 {s1:.1f}초 (수집 {r1['timing']['collect']}초) · 새로 색인 {len(r1['collect']['indexed'])}건",
                      f"두 번째 (같은 질문 · 수집 건너뜀 · 다시 생성): 전체 {s2:.1f}초 (수집 {r2['timing']['collect']}초)",
                      f"세 번째 (답변 캐시): {s3:.1f}초 · cached={r3.get('cached')}", "",
                      "답변은 생성되는 대로 화면에 흘러나오므로(스트리밍) 첫 글자는 전체 시간보다 빨리 보인다. 단계별 시간: 설계문서 8절(NF2001)."])


def c21() -> str:
    key = os.getenv("OPENAI_API_KEY", "").strip()
    tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8").stdout.split()
    env_tracked = [f for f in tracked if Path(f).name == ".env"]
    pat = re.compile(r"(?<![A-Za-z0-9])sk-(?=[A-Za-z0-9_-]*\d)[A-Za-z0-9_-]{20,}|S\d{2}P\d{2}[A-Z0-9]{2,}[-_][A-Za-z0-9_-]{16,}")
    hit_val, hit_pat, scanned = [], [], 0
    for f in tracked:
        p = ROOT / f
        if p.suffix.lower() in (".png", ".jpg", ".zip", ".pdf", ".sqlite3") or not p.is_file():
            continue
        t = p.read_text(encoding="utf-8", errors="ignore")
        scanned += 1
        if key and key in t:
            hit_val.append(f)
        if pat.search(t) and "tests/" not in f:
            hit_pat.append(f)
    zips = sorted((ROOT / "submission").glob("*.zip"))
    zip_hits, zip_env = [], 0
    if zips:
        z = zipfile.ZipFile(zips[-1])
        for n in z.namelist():
            if n.endswith(".env"):
                zip_env += 1
            if not n.endswith((".png", ".jpg")) and key and key.encode() in z.read(n):
                zip_hits.append(n)
    ignored = subprocess.run(["git", "check-ignore", ".env"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    return "\n".join([
        f"실제 키 값으로 검색 (값은 출력하지 않음): 저장소 추적 파일 {scanned}개 중 {len(hit_val)}건 · 제출 zip 안 {len(zip_hits)}건",
        f"키 형태(sk-… · S16P…) 문자열: {len(hit_pat)}건 (테스트의 가짜 키 'sk-test-not-used' 제외)",
        f".env 가 git 에 올라가 있음: {'예' if env_tracked else '아니오'} · .gitignore 로 제외: {'예' if ignored == '.env' else '아니오'} · 제출 zip 안 .env: {zip_env}개",
        "", "화면 노출: 일부러 내부 오류를 낸 API 테스트(tests/api_test.py '내부 오류는 500 · 안내 문구만')에서 응답에 키 · 'Traceback' · 예외 문구가 없음을 확인. "
        "화면 오류 문구는 crate/service/rag_service.py user_message 의 안내 문구만 쓴다. 프롬프트 전문은 화면 · API 응답 어디에도 내보내지 않는다."])


def c22() -> str:
    roles = {"crate/data_prep": "데이터 준비 (도메인에 묶인 부분: 앨범 수집 · 색인 텍스트 · 프롬프트)", "crate/collect": "외부 문서 수집 · 청킹",
             "crate/vectorstore": "벡터 DB 컬렉션 · 색인", "crate/rag": "검색 · 근거 병합 · LangGraph(retrieve → generate)",
             "crate/service": "서비스 기능 (질의응답 · 디깅 · 특화 기능, 두 화면 공통)", "crate/api": "웹 화면용 API (요청 · 응답 스키마)",
             "crate/core": "설정 · LLM · HTTP(호출 예절)", "apps/streamlit": "Streamlit 화면", "apps/web": "HTML · CSS · JS 화면"}
    out = []
    for d, role in roles.items():
        files = sorted(p.name for p in (ROOT / d).glob("*") if p.suffix in (".py", ".js", ".html", ".css"))
        out.append(f"{d:<20} {role}\n    {', '.join(files)}")
    return "\n".join(out)


def c23() -> str:
    from crate.core import http
    s = http.PoliteSession()
    retry = s.session.adapters["https://"].max_retries
    ua = s.session.headers["User-Agent"]
    contact = os.getenv("WIKI_CONTACT", "").strip()
    return "\n".join([
        "crate/core/http.py PoliteSession (위키백과 · Wikidata · MusicBrainz · 커버 · 미리듣기 호출이 모두 이 세션을 쓴다)",
        f"  재시도: 최대 {retry.total}회 · 지수 대기 backoff_factor={retry.backoff_factor} · 대상 상태 코드 {sorted(retry.status_forcelist)} · Retry-After 따름={retry.respect_retry_after_header}",
        "  호출 간격: 요청 시작 간격을 min_interval 이상으로 강제 (위키백과 0.5초 · 미리듣기 3초 · MusicBrainz 1초 이상)",
        f"  User-Agent: '{ua.replace(contact, '<연락처>') if contact else ua}' · 연락처 포함: {'예' if contact and contact in ua else '아니오'} (.env WIKI_CONTACT, 값은 출력하지 않음)",
        "  임베딩 일괄 색인: crate/collect/reindex.py _with_retry — 일시 오류 3 · 6 · 12초 간격 재시도"])


def c24() -> str:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    sec = readme[readme.index("## 4. 데이터와 출처"):readme.index("## 5. 폴더 구조")]
    return "README.md '4. 데이터와 출처 (NF2007)' 절:\n\n" + sec + "\n상세 표: data/SOURCES.md · 화면: 컬렉션 현황(14_collection.png) 하단 출처표"


CHECKS = {1: ("F2001", "항목 수 = 색인 청크 수 · 색인 텍스트", c01), 2: ("F2002", "두 번 색인해도 청크 수 불변", c02),
          3: ("F2003 · F2004", "검색어 목록 · 선별 / 버림", c03), 4: ("F2004 · NF2002", "같은 질문 재수집 없음", c04),
          5: ("F2005", "청크 크기 변경 → 청크 수 변화", c05), 6: ("F2006", "Top-k 변경 → 근거 목록 변화", c06),
          7: ("F2007", "LangGraph retrieve · generate", c07), 8: ("F2008", "근거 번호 = 근거 목록 · 출처 구분", c08),
          9: ("F2007 · F2008", "문서에 없는 질문", c09), 11: ("F2011", "조건 탐색 결과 대조", c11),
          16: ("F2014", "유사도 vs MMR", c16), 20: ("NF2001", "처리 시간", c20), 21: ("NF2003 · NF2004", "키 · 내부 정보", c21),
          22: ("NF2005", "모듈 분리", c22), 23: ("NF2006", "외부 호출 예절", c23), 24: ("NF2007", "출처 · 이용 조건", c24)}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="체크리스트 증빙 만들기")
    ap.add_argument("--only", nargs="*", type=int)
    ap.add_argument("--chunk-count", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args()
    if args.chunk_count:
        _chunk_count()
        return
    OUT.mkdir(parents=True, exist_ok=True)
    for no, (req, title, fn) in CHECKS.items():
        if args.only and no not in args.only:
            continue
        print(f"[{no}] {req} {title} …", flush=True)
        buf = io.StringIO()
        try:
            with redirect_stdout(buf):
                body = fn()
        except Exception as exc:  # 실패도 그대로 기록한다 (통과로 적지 않기 위해)
            body = f"실행 실패: {type(exc).__name__}: {exc}"
        path = OUT / f"{no:02d}_{req.split(' ')[0]}.txt"
        path.write_text(header(no, req, title) + body + "\n", encoding="utf-8")
        print("    → " + str(path.relative_to(ROOT)), flush=True)


if __name__ == "__main__":
    main()
