"""외부 문서 수집 · 색인 파이프라인 (F2003 · F2004 · F2005, RAG 2).

질문 1개에 대해:
  0) 항목 자체 문서(앨범 위키 문서)는 선별 · 길이 규칙과 무관하게 항상 수집 · 색인한다.
  1) 프롬프트 1 로 검색어를 뽑는다.
  2) 이미 수집한 검색어는 건너뛴다 (NF2002).
  3) 남은 검색어로 위키백과 후보를 모으고, 프롬프트 2 가 제목 · 요약만 보고 색인할 문서를 고른다.
  4) 고른 문서의 본문을 받아 청킹하고 docs 컬렉션에 색인한다. 청크 ID = "항목ID:문서ID:순번".

무엇을 수집 · 선별 · 폐기했는지는 수집 기록(collect_log.json)에 남겨 검증(4.2)과 화면 표시에 쓴다.
"""
import json
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Callable

from langchain_core.messages import HumanMessage, SystemMessage

from crate.collect.chunking import chunk_document, chunk_records
from crate.collect.documents import SourceDocument
from crate.collect.musicbrainz import MusicBrainzSource
from crate.collect.wikipedia import Candidate, WikipediaSource
from crate.core import llm
from crate.core.config import path, settings
from crate.data_prep import domain, prompts
from crate.vectorstore import store

Progress = Callable[[str], None]
OWN_QUERY = "(항목 문서)"

# 출처 종류별 청킹 (F2016): 서술형 위키 문서는 섹션 + 글자 수 · 중복, 구조화된 수록곡은 레코드(줄) 단위
CHUNKERS = {"wikipedia": chunk_document, "musicbrainz": chunk_records}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _norm(query: str) -> str:
    return re.sub(r"\s+", " ", query.strip().lower())


# ------------------------------------------------------------------ 수집 기록
@contextmanager
def _file_lock(lock_path, timeout: float = 30.0):
    """O_EXCL 로 잠금 파일을 만드는 프로세스 간 잠금. 30초 넘게 남은 잠금은 죽은 프로세스의 것으로 보고 치운다."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    while True:
        try:
            fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except (FileExistsError, PermissionError):
            # Windows 는 다른 프로세스가 잠금 파일을 지우는 중이면 PermissionError 를 낸다 → 잠금 중과 같이 기다린다
            try:
                if time.time() - lock_path.stat().st_mtime > timeout:
                    lock_path.unlink(missing_ok=True)
                    continue
            except (FileNotFoundError, PermissionError):
                pass
            if time.time() - t0 > timeout:
                raise TimeoutError("수집 기록 잠금을 얻지 못했습니다")
            time.sleep(0.05)
    try:
        yield
    finally:
        os.close(fd)
        for _ in range(40):
            try:
                lock_path.unlink(missing_ok=True)
                break
            except PermissionError:  # 다른 프로세스가 같은 순간 열어 보는 중
                time.sleep(0.05)


class CollectLog:
    """항목별로 수집한 검색어와 색인한 문서를 기록한다. 벡터 DB 와 같은 폴더에 둬서 DB 를 지우면 기록도 같이 지운다."""

    def __init__(self):
        self.path = path("chroma_dir") / "collect_log.json"
        self._lock = threading.Lock()
        self.data = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}

    def item(self, item_id: str) -> dict:
        return self.data.setdefault(item_id, {"own": {}, "queries": {}, "docs": {}})

    def has_query(self, item_id: str, lang: str, query: str) -> bool:
        return f"{lang}::{_norm(query)}" in self.item(item_id)["queries"]

    def add_query(self, item_id: str, lang: str, query: str, selected: list[str], discarded: list[str]) -> None:
        self.item(item_id)["queries"][f"{lang}::{_norm(query)}"] = {
            "query": query, "lang": lang, "at": _now(), "selected": selected, "discarded": discarded,
        }

    def docs(self, item_id: str) -> dict[str, dict]:
        return self.item(item_id)["docs"]

    def save(self) -> None:
        """디스크의 최신 기록과 합쳐서 쓴다. 앱 서버와 수집기 여러 개가 동시에 돌아도 서로의 기록을 지우지 않게
        (프로세스 간 잠금 파일로 읽기-병합-쓰기를 한 번에 한 프로세스만 하도록)."""
        with self._lock, _file_lock(self.path.with_suffix(".lock")):
            self.path.parent.mkdir(parents=True, exist_ok=True)
            if self.path.exists():
                try:
                    disk = json.loads(self.path.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    disk = {}
                for item_id, entry in disk.items():
                    mine = self.data.setdefault(item_id, {"own": {}, "queries": {}, "docs": {}})
                    for part in ("own", "queries", "docs"):
                        for k, v in entry.get(part, {}).items():
                            mine.setdefault(part, {}).setdefault(k, v)
            tmp = self.path.with_suffix(f".{os.getpid()}.tmp")
            tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=1), encoding="utf-8")
            # Windows 는 다른 프로세스가 읽는 순간의 파일을 바꿔치기하지 못하므로(액세스 거부) 잠깐씩 다시 시도한다
            for attempt in range(40):
                try:
                    tmp.replace(self.path)
                    break
                except PermissionError:
                    if attempt == 39:
                        raise
                    time.sleep(0.05)


_log: CollectLog | None = None


def collect_log() -> CollectLog:
    global _log
    if _log is None:
        _log = CollectLog()
    return _log


# ------------------------------------------------------------------ 결과 보고
@dataclass
class CollectReport:
    item_id: str
    queries: list[dict] = field(default_factory=list)          # 프롬프트 1 이 뽑은 검색어
    skipped_queries: list[dict] = field(default_factory=list)  # 이미 수집해서 건너뛴 검색어
    candidates: list[dict] = field(default_factory=list)       # 검색 후보 전체
    selected: list[dict] = field(default_factory=list)         # 프롬프트 2 가 고른 문서
    discarded: list[dict] = field(default_factory=list)        # 버린 문서와 이유
    indexed: list[dict] = field(default_factory=list)          # 이번에 새로 색인한 문서
    rewrite_en: str = ""                                       # 문서 내 검색용 영어 문장 (프롬프트 1)
    standalone: str = ""                                       # 이전 대화로 지시어를 푼 완결된 질문 (프롬프트 1)
    keywords: list[str] = field(default_factory=list)         # 문서에서 그대로 찾을 고유명사 (프롬프트 1, 어휘 검색)
    notes: list[str] = field(default_factory=list)

    @property
    def reused_only(self) -> bool:
        return not self.indexed

    def to_dict(self) -> dict:
        return asdict(self)


# ------------------------------------------------------------------ 색인
def prepare_document(item: dict, doc: SourceDocument, query: str, own: bool = False, scope_title: str | None = None):
    """문서 1개 → (청크 Document 목록, 청크 ID 목록, 수집 기록 항목). 색인은 하지 않는다 (일괄 색인 · 재색인에서 함께 쓴다).
    item["id"] 가 검색 범위(item_id)가 된다: 앨범 ID, 또는 아티스트 · 프로듀서 문서는 "E:<QID>"."""
    from langchain_core.documents import Document

    cfg = settings()["chunking"]
    chunker = CHUNKERS.get(doc.source_type, chunk_document)
    chunks = chunker(doc.text, doc.title, cfg["chunk_size"], cfg["chunk_overlap"])
    item_id = item["id"]
    base = {
        "source_type": doc.source_type,
        "doc_id": doc.doc_id,
        "doc_title": doc.title,
        "url": doc.url,
        "lang": doc.lang,
        "item_id": item_id,
        "item_title": scope_title or domain.display_name(item),
        "query": query,
        "collected_at": doc.fetched_at,
        "own": own,
    }
    documents = [Document(page_content=c.content, metadata={**base, "section": c.section, "chunk_index": c.index}) for c in chunks]
    ids = [f"{item_id}:{doc.doc_id}:{c.index}" for c in chunks]
    entry = {
        "title": doc.title, "url": doc.url, "lang": doc.lang, "pageid": doc.pageid,
        "source_type": doc.source_type, "query": query, "own": own, "chunks": len(chunks),
        "chunk_size": cfg["chunk_size"], "chunk_overlap": cfg["chunk_overlap"], "indexed_at": _now(),
    }
    return documents, ids, entry


def index_document(item: dict, doc: SourceDocument, query: str, own: bool = False, scope_title: str | None = None) -> int:
    """문서 1개를 청킹해 docs 컬렉션에 넣는다. 같은 (범위, 문서)의 이전 청크는 먼저 지운다(청크 설정 변경 대비)."""
    documents, ids, entry = prepare_document(item, doc, query, own, scope_title)
    if not documents:
        return 0
    store.delete_where("docs", {"$and": [{"item_id": item["id"]}, {"doc_id": doc.doc_id}]})
    store.store("docs").add_documents(documents, ids=ids)
    collect_log().docs(item["id"])[doc.doc_id] = entry
    return len(documents)


# ------------------------------------------------------------------ 프롬프트 1 · 2
CITE_MARK = re.compile(r"\[근거\s*[\d,\s，]+\]")


def format_history(history: list[dict] | None, max_messages: int = 6, max_chars: int = 400) -> str:
    """이전 대화 → 프롬프트 1 의 [이전 대화] 블록. 최근 max_messages 개만, 근거 표기는 빼고 max_chars 자로 자른다.
    history: [{"role": "user" | "assistant", "text": "..."}] (오래된 순)"""
    turns = []
    for h in (history or [])[-max_messages:]:
        text = CITE_MARK.sub("", str(h.get("text") or "")).strip().replace("\n", " ")
        if text:
            who = "사용자" if h.get("role") == "user" else "답변"
            turns.append(f"{who}: {text[:max_chars]}{'…' if len(text) > max_chars else ''}")
    return prompts.HISTORY_BLOCK.format(turns="\n".join(turns)) if turns else ""


@dataclass
class QueryPlan:
    """프롬프트 1 의 결과."""
    queries: list[dict]   # 외부 문서(위키백과) 검색어 [{query, lang, reason}]
    rewrite_en: str       # 수집된 문서 안에서 찾을 영어 검색문 (교차 언어 검색)
    standalone: str       # 이전 대화로 지시어를 푼 완결된 질문
    keywords: list[str]   # 문서에서 글자 그대로 찾을 고유명사 (어휘 검색)


def extract_queries(item: dict, question: str, history: list[dict] | None = None) -> QueryPlan:
    """프롬프트 1. 실패하면 ValueError."""
    cfg = settings()["collect"]
    messages = [
        SystemMessage(prompts.QUERY_SYSTEM.format(max_queries=cfg["max_queries"])),
        HumanMessage(prompts.QUERY_USER.format(item=domain.item_brief(item), question=question,
                                               history=format_history(history))),
    ]
    raw = llm.parse_json(llm.chat_model("query").invoke(messages).content)
    rewrite, standalone, keywords = "", "", []
    if isinstance(raw, dict):
        rewrite = str(raw.get("rewrite_en") or "").strip()
        standalone = str(raw.get("standalone") or "").strip()
        keywords = clean_keywords(item, raw.get("keywords"))
        raw = raw.get("queries") or next((v for v in raw.values() if isinstance(v, list)), [])
    out, seen = [], set()
    for q in raw if isinstance(raw, list) else []:
        if isinstance(q, str):
            q = {"query": q}
        text = str(q.get("query", "")).strip()
        lang = q.get("lang") if q.get("lang") in cfg["languages"] else "en"
        if text and (lang, _norm(text)) not in seen:
            seen.add((lang, _norm(text)))
            out.append({"query": text, "lang": lang, "reason": str(q.get("reason", ""))})
    return QueryPlan(out[: cfg["max_queries"]], rewrite, standalone or question, keywords)


# 거의 모든 앨범 문서에 나오는 말 — 어휘 검색에서 변별력이 없다
GENERIC_TERMS = {"album", "albums", "song", "songs", "track", "tracks", "record", "records", "label", "rap",
                 "hip hop", "hip-hop", "music", "release", "released", "single", "singles", "producer", "artist",
                 "sample", "samples", "sampled", "sampling"}


def clean_keywords(item: dict, raw) -> list[str]:
    """어휘 검색용 고유명사. 앨범 제목 · 아티스트처럼 범위 안 모든 문서에 나오는 말, 너무 짧은 말은 뺀다."""
    common = {_norm(x) for x in [item["title"], *item["artists"], *item.get("artists_ko", [])]} | GENERIC_TERMS
    out = []
    for k in raw if isinstance(raw, list) else []:
        k = str(k).strip()
        if len(k) >= 3 and _norm(k) not in common and k not in out:
            out.append(k)
    return out[:5]


def select_candidates(item: dict, question: str, candidates: list[Candidate]) -> dict[int, str]:
    """프롬프트 2. {후보 번호(1부터): 이유}"""
    cfg = settings()["collect"]
    listing = "\n".join(
        f"[{i}] ({c.lang}) {c.title} — {c.snippet.replace(chr(10), ' ')[:300]}" for i, c in enumerate(candidates, 1)
    )
    messages = [
        SystemMessage(prompts.SELECT_SYSTEM.format(max_select=cfg["max_select"])),
        HumanMessage(prompts.SELECT_USER.format(item=domain.item_brief(item), question=question, candidates=listing)),
    ]
    raw = llm.parse_json(llm.chat_model("select").invoke(messages).content)
    picked: dict[int, str] = {}
    for x in raw if isinstance(raw, list) else []:
        x = x if isinstance(x, dict) else {"id": x}
        try:
            i = int(x.get("id"))
        except (TypeError, ValueError):
            continue
        if 1 <= i <= len(candidates) and i not in picked:
            picked[i] = str(x.get("reason", ""))
    return dict(list(picked.items())[: cfg["max_select"]])


# ------------------------------------------------------------------ 파이프라인
def _own(item: dict, report: CollectReport, key: str, label: str, fetch: Callable[[], SourceDocument | None],
         progress: Progress) -> None:
    own = collect_log().item(item["id"])["own"]
    if key in own:
        return
    progress(f"{domain.ITEM_NOUN} 문서 수집: {label}")
    try:
        doc = fetch()
    except Exception as exc:  # 보조 출처가 실패해도 질문 처리는 계속한다
        if key == "musicbrainz":
            report.notes.append(f"MusicBrainz 수록곡을 가져오지 못했습니다 ({type(exc).__name__}).")
            return
        raise
    if doc is None:
        report.notes.append(f"{domain.ITEM_NOUN} 문서를 찾지 못함: {label}")
        own[key] = None  # 없는 문서를 매번 다시 찾지 않는다
        return
    n = index_document(item, doc, OWN_QUERY, own=True)
    own[key] = doc.doc_id
    report.indexed.append({"doc_id": doc.doc_id, "title": doc.title, "url": doc.url, "lang": doc.lang,
                           "chunks": n, "own": True, "source_type": doc.source_type})


def ensure_own_documents(item: dict, report: CollectReport, wiki: WikipediaSource, progress: Progress,
                         sources: tuple[str, ...] = ("wikipedia", "musicbrainz")) -> None:
    """항목 자체 문서(위키 ko/en + MusicBrainz 수록곡)는 어떤 제외 규칙보다 우선해 항상 색인한다 (F2003 · F2004 · F2016).
    sources 로 출처를 나눌 수 있다(일괄 수집 때 위키 · MusicBrainz 를 별도 프로세스로 병렬 실행)."""
    if "wikipedia" in sources:
        for lang, title in domain.item_wiki_titles(item).items():
            _own(item, report, lang, f"{title} ({lang})", lambda t=title, l=lang: wiki.fetch(t, l), progress)
    rg = domain.item_release_group(item)
    if rg and "musicbrainz" in sources:
        mb = MusicBrainzSource()
        _own(item, report, "musicbrainz", "수록곡 · 크레딧 (MusicBrainz)",
             lambda: mb.fetch(rg, item["title"], ", ".join(item["artists"])), progress)


def collect_for_question(item: dict, question: str, progress: Progress | None = None,
                         history: list[dict] | None = None, external: bool = True) -> CollectReport:
    """external=False 면 프롬프트 1(검색문 · 어휘 검색어)까지만 하고 외부 문서는 찾지 않는다.
    두 앨범 비교처럼, 질문에 다른 앨범이 나와 그 앨범 문서가 이 앨범 범위에 섞여 들어오면 안 되는 경우."""
    progress = progress or (lambda _msg: None)
    cfg = settings()["collect"]
    log = collect_log()
    wiki = WikipediaSource()
    report = CollectReport(item_id=item["id"])

    ensure_own_documents(item, report, wiki, progress)
    log.save()

    progress("검색어 추출 중 (프롬프트 1)")
    try:
        plan = extract_queries(item, question, history)
        report.queries, report.rewrite_en, report.standalone, report.keywords = (
            plan.queries, plan.rewrite_en, plan.standalone, plan.keywords)
    except ValueError:
        report.notes.append("검색어 추출 결과를 해석하지 못해 항목 문서만 사용합니다.")

    if not external:
        report.notes.append("두 앨범 비교는 두 앨범이 이미 가진 문서(앨범 · 인물)만 근거로 씁니다.")
        log.save()
        return report

    new_queries = []
    for q in report.queries:
        (report.skipped_queries if log.has_query(item["id"], q["lang"], q["query"]) else new_queries).append(q)

    # 후보 모으기: 이미 색인한 문서(이 앨범 범위 + 이 앨범 아티스트 · 프로듀서의 엔티티 문서)와 검색어 간 중복은 뺀다.
    # 엔티티 문서는 앨범 질문 때 함께 검색되므로 앨범 범위에 다시 넣을 필요가 없다.
    indexed_ids = set(log.docs(item["id"]))
    for scope in domain.entity_scopes(item):
        indexed_ids |= set(log.docs(scope))
    candidates: list[Candidate] = []
    found_by: dict[str, dict] = {}
    # 검색은 병렬로 보낸다(세션이 요청 시작 간격을 지키므로 API 예절은 그대로). 결과는 검색어 순서대로 합친다.
    if new_queries:
        progress("위키백과 검색: " + ", ".join(f"{q['query']} ({q['lang']})" for q in new_queries))
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda q: wiki.search(q["query"], q["lang"], cfg["candidates_per_query"]), new_queries))
    for q, found in zip(new_queries, results):
        for c in found:
            if c.doc_id in indexed_ids or c.doc_id in found_by:
                continue
            found_by[c.doc_id] = q
            candidates.append(c)
    report.candidates = [{"doc_id": c.doc_id, "title": c.title, "lang": c.lang, "query": found_by[c.doc_id]["query"]} for c in candidates]

    picked: dict[int, str] = {}
    if candidates:
        progress(f"후보 {len(candidates)}건 중 색인할 문서 선별 (프롬프트 2)")
        try:
            picked = select_candidates(item, report.standalone or question, candidates)
        except ValueError:
            report.notes.append("후보 선별 결과를 해석하지 못해 새 문서를 색인하지 않았습니다.")

    chosen = [c for i, c in enumerate(candidates, 1) if i in picked]
    if chosen:
        progress("문서 수집 · 색인: " + ", ".join(c.title for c in chosen))

    def fetch_and_index(c: Candidate):
        doc = wiki.fetch(c.title, c.lang, pageid=c.pageid)
        if doc is None or len(doc.text) < cfg["min_doc_chars"]:
            return doc, 0
        return doc, index_document(item, doc, found_by[c.doc_id]["query"])

    # 본문 수집 + 임베딩도 문서별로 병렬 처리한다(기록 순서는 후보 순서 유지)
    with ThreadPoolExecutor(max_workers=4) as pool:
        fetched = dict(zip((c.doc_id for c in chosen), pool.map(fetch_and_index, chosen)))

    per_query: dict[str, dict[str, list[str]]] = {}
    for i, c in enumerate(candidates, 1):
        q = found_by[c.doc_id]
        bucket = per_query.setdefault(f"{q['lang']}::{q['query']}", {"selected": [], "discarded": []})
        entry = {"doc_id": c.doc_id, "title": c.title, "lang": c.lang, "url": c.url}
        if i not in picked:
            report.discarded.append({**entry, "reason": "선별 제외 (프롬프트 2)"})
            bucket["discarded"].append(c.doc_id)
            continue
        report.selected.append({**entry, "reason": picked[i]})
        doc, n = fetched[c.doc_id]
        if doc is None or len(doc.text) < cfg["min_doc_chars"]:
            report.discarded.append({**entry, "reason": f"본문 없음 또는 {cfg['min_doc_chars']}자 미만"})
            bucket["discarded"].append(c.doc_id)
            continue
        report.indexed.append({"doc_id": doc.doc_id, "title": doc.title, "url": doc.url, "lang": doc.lang,
                               "chunks": n, "own": False, "source_type": doc.source_type})
        bucket["selected"].append(c.doc_id)

    for q in new_queries:
        b = per_query.get(f"{q['lang']}::{q['query']}", {"selected": [], "discarded": []})
        log.add_query(item["id"], q["lang"], q["query"], b["selected"], b["discarded"])
    log.save()
    return report


def collected_documents(item_id: str) -> list[dict]:
    """화면 표시용: 이 항목에 대해 색인된 문서 목록."""
    return [{"doc_id": k, **v} for k, v in collect_log().docs(item_id).items()]
