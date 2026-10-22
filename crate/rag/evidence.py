"""근거 목록 구성 · 번호 부여 · 인용 추출 (F2006 ~ F2008)."""
import hashlib
import re
from dataclasses import asdict, dataclass

from crate.data_prep import domain

# 출처 유형 → 화면 표시 이름 (F2007, F2016)
SOURCE_LABELS = {
    "meta": domain.META_SOURCE_LABEL,
    "wikipedia": "위키백과",
    "musicbrainz": "MusicBrainz",
}

CITE_RE = re.compile(r"\[근거\s*(\d+(?:\s*[,，]\s*\d+)*)\]")


@dataclass
class Evidence:
    n: int
    chunk_id: str
    source_type: str
    source_label: str
    title: str
    url: str
    content: str
    section: str = ""
    lang: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def _key(content: str) -> str:
    return hashlib.sha1(re.sub(r"\s+", " ", content).strip().encode("utf-8")).hexdigest()


def build_evidence(chunks: list[dict]) -> list[Evidence]:
    """chunks: [{"id", "content", "metadata"}] — 순서대로 번호를 붙이고, ID 또는 본문이 같은 청크는 하나만 남긴다."""
    out, seen_ids, seen_text = [], set(), set()
    for c in chunks:
        k = _key(c["content"])
        if c["id"] in seen_ids or k in seen_text:
            continue
        seen_ids.add(c["id"])
        seen_text.add(k)
        m = c["metadata"]
        st = m.get("source_type", "wikipedia")
        title = m.get("title") if st == "meta" else m.get("doc_title", "")
        label = SOURCE_LABELS.get(st, st)
        scope = str(m.get("item_id", ""))
        if scope.startswith(domain.ENTITY_PREFIX):  # 아티스트 · 프로듀서 문서
            label = f"{label} (인물)"
        elif scope.startswith(domain.SAMPLE_PREFIX):  # 샘플 원곡 문서
            label = f"{label} (원곡)"
        elif str(m.get("query", "")).startswith("수록곡 문서:"):  # 힙합 곡 단위 문서
            label = f"{label} (곡)"
        out.append(Evidence(
            n=len(out) + 1, chunk_id=c["id"], source_type=st, source_label=label,
            title=title or "", url=m.get("url", ""), content=c["content"],
            section=m.get("section", ""), lang=m.get("lang", ""),
        ))
    return out


def format_for_prompt(evidence: list[Evidence]) -> str:
    if not evidence:
        return "(근거 없음)"
    return "\n\n".join(f"[근거 {e.n}] ({e.source_label}) {e.title}\n{e.content}" for e in evidence)


def cited_numbers(answer: str) -> list[int]:
    nums: list[int] = []
    for m in CITE_RE.finditer(answer):
        for part in re.split(r"[,，]", m.group(1)):
            n = int(part.strip())
            if n not in nums:
                nums.append(n)
    return nums


def cited_evidence(answer: str, evidence: list[Evidence]) -> list[Evidence]:
    """답변 본문에 실제로 인용된 근거만, 인용 번호 순으로 (F2008)."""
    by_n = {e.n: e for e in evidence}
    return [by_n[n] for n in sorted(cited_numbers(answer)) if n in by_n]
