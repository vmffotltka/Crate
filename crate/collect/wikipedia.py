"""위키백과 문서 출처 (F2004 의 검색 · 본문 수집 부분).

- search(): 검색어로 후보를 모은다. 후보 선별 프롬프트(프롬프트 2)에 보여줄 제목과 짧은 요약만 받는다.
- fetch():  선별된 문서의 본문(평문)과 원문 URL 을 받는다. 본문은 pageid 기준으로 디스크에 캐시한다.

이용 조건: CC BY-SA 4.0. 근거 표시 때 제목과 원문 URL 을 함께 보여준다 (NF2007).
"""
import json
import os
import re
import threading
from dataclasses import asdict, dataclass
from datetime import datetime, timezone

from crate.collect.documents import SourceDocument
from crate.core.config import path, settings
from crate.core.http import PoliteSession

API = "https://{lang}.wikipedia.org/w/api.php"
SOURCE_TYPE = "wikipedia"

# 본문 끝의 참고문헌 · 링크 목록은 근거로 쓸 내용이 없어 잘라낸다.
TAIL_SECTIONS = {
    "en": ("References", "External links", "See also", "Notes", "Further reading", "Bibliography", "Citations", "Sources"),
    "ko": ("각주", "외부 링크", "같이 보기", "참고 문헌", "참고문헌", "출처", "내용주", "참조"),
}
SECTION_RE = re.compile(r"^(={2,})\s*(.+?)\s*\1\s*$", re.M)


@dataclass
class Candidate:
    title: str
    lang: str
    pageid: int
    snippet: str
    url: str
    source_type: str = SOURCE_TYPE

    @property
    def doc_id(self) -> str:
        return f"wiki-{self.lang}-{self.pageid}"


WikiDocument = SourceDocument  # 이전 이름 호환


def page_url(lang: str, title: str) -> str:
    return f"https://{lang}.wikipedia.org/wiki/{title.replace(' ', '_')}"


def strip_tail_sections(text: str, lang: str) -> str:
    names = TAIL_SECTIONS.get(lang, ()) + TAIL_SECTIONS["en"]
    for m in SECTION_RE.finditer(text):
        if m.group(2) in names:
            return text[: m.start()].rstrip()
    return text


def drop_empty_sections(text: str) -> str:
    """표만 있던 섹션(곡 목록, 차트 등)은 평문 추출 후 제목만 남으므로 지운다.
    다음 내용 줄이 같거나 상위 수준의 제목(또는 문서 끝)이면 빈 섹션이다."""
    lines = text.split("\n")
    kept = []
    for i, line in enumerate(lines):
        m = SECTION_RE.match(line)
        if m:
            level = len(m.group(1))
            nxt = next((l for l in lines[i + 1 :] if l.strip()), None)
            nm = SECTION_RE.match(nxt) if nxt else None
            if nxt is None or (nm and len(nm.group(1)) <= level):
                continue
        kept.append(line)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()


def clean_text(text: str, lang: str) -> str:
    return drop_empty_sections(strip_tail_sections(text, lang))


class WikipediaSource:
    def __init__(self, http: PoliteSession | None = None):
        self.http = http or PoliteSession(min_interval=settings()["collect"]["min_interval_sec"])
        self.cache_dir = path("cache_dir") / "wiki"

    def _get(self, lang: str, params: dict) -> dict:
        base = {"action": "query", "format": "json", "formatversion": 2, "maxlag": 5}
        return self.http.get_json(API.format(lang=lang), {**base, **params})

    def search(self, query: str, lang: str, limit: int = 5) -> list[Candidate]:
        data = self._get(lang, {
            "generator": "search", "gsrsearch": query, "gsrlimit": limit, "gsrnamespace": 0,
            "prop": "extracts|info", "exintro": 1, "explaintext": 1, "exchars": 300, "exlimit": limit,
            "inprop": "url",
        })
        pages = sorted(data.get("query", {}).get("pages", []), key=lambda p: p.get("index", 0))
        return [
            Candidate(
                title=p["title"], lang=lang, pageid=p["pageid"],
                snippet=(p.get("extract") or "").strip(),
                url=p.get("fullurl") or page_url(lang, p["title"]),
            )
            for p in pages if "missing" not in p
        ]

    def fetch(self, title: str, lang: str, pageid: int | None = None) -> WikiDocument | None:
        """본문 수집. 리다이렉트를 따라가고, 이미 받은 문서는 네트워크 없이 캐시에서 읽는다.
        pageid 를 알면(검색 후보) 그것으로, 모르면 제목 → pageid 색인으로 캐시를 찾는다."""
        pageid = pageid or self._title_index(lang).get(title)
        if pageid and (cached := self._read_cache(lang, pageid)):
            return cached
        data = self._get(lang, {
            "titles": title, "redirects": 1, "prop": "extracts|info",
            "explaintext": 1, "exsectionformat": "wiki", "inprop": "url",
        })
        pages = data.get("query", {}).get("pages", [])
        if not pages or "missing" in pages[0]:
            return None
        p = pages[0]
        text = clean_text((p.get("extract") or "").strip(), lang)
        if not text:
            return None
        doc = SourceDocument(
            doc_id=f"wiki-{lang}-{p['pageid']}", title=p["title"], lang=lang, pageid=p["pageid"],
            url=p.get("fullurl") or page_url(lang, p["title"]), text=text,
            fetched_at=datetime.now(timezone.utc).isoformat(timespec="seconds"), source_type=SOURCE_TYPE,
        )
        self._write_cache(doc)
        self._remember_title(lang, {title, doc.title}, doc.pageid)
        return doc

    def _cache_path(self, lang: str, pageid: int):
        return self.cache_dir / lang / f"{pageid}.json"

    def _index_path(self, lang: str):
        return self.cache_dir / lang / "_titles.json"

    def _title_index(self, lang: str) -> dict[str, int]:
        p = self._index_path(lang)
        try:  # 다른 수집 프로세스가 쓰는 도중일 수 있다. 색인은 캐시일 뿐이라 못 읽으면 비운 채로 진행
            return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        except (OSError, ValueError):
            return {}

    def _remember_title(self, lang: str, titles: set[str], pageid: int) -> None:
        index = self._title_index(lang)
        index.update({t: pageid for t in titles})
        p = self._index_path(lang)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(f".{os.getpid()}.{threading.get_ident()}.tmp")
        tmp.write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")
        try:
            tmp.replace(p)
        except PermissionError:  # Windows: 다른 프로세스가 읽는 중이면 이번 갱신은 건너뛴다(다음에 다시 기록됨)
            tmp.unlink(missing_ok=True)

    def _read_cache(self, lang: str, pageid: int) -> SourceDocument | None:
        p = self._cache_path(lang, pageid)
        if p.exists():
            return SourceDocument(**json.loads(p.read_text(encoding="utf-8")))
        return None

    def cached(self, info: dict) -> SourceDocument | None:
        """수집 기록 1건으로 캐시된 본문을 다시 읽는다 (재색인용, 네트워크 없음)."""
        return self._read_cache(info["lang"], info["pageid"])

    def _write_cache(self, doc: WikiDocument) -> None:
        p = self._cache_path(doc.lang, doc.pageid)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(asdict(doc), ensure_ascii=False), encoding="utf-8")
