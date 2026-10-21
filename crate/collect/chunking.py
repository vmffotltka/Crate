"""외부 문서 청킹 (F2005). 청크 크기 · 중복 길이는 settings.chunking 에서 받는다.

위키 문서는 섹션 경계가 의미 경계이므로 섹션별로 먼저 나눈 뒤 청크 크기로 자른다.
각 청크 앞에 "[문서 제목 > 섹션]" 머리말을 붙여, 잘린 조각만 봐도 무엇에 대한 내용인지 임베딩에 남긴다.
"""
import re
from dataclasses import dataclass

from langchain_text_splitters import RecursiveCharacterTextSplitter

SECTION_RE = re.compile(r"^(={2,})\s*(.+?)\s*\1\s*$", re.M)
INTRO = "개요"


@dataclass
class Chunk:
    index: int
    section: str
    content: str  # 머리말 포함, 색인 · 근거 표시에 쓰는 텍스트


def split_sections(text: str) -> list[tuple[str, str]]:
    """'== 제목 ==' 표기로 (섹션 경로, 본문) 목록을 만든다. 첫 제목 앞 본문은 '개요'."""
    sections, stack, pos, current = [], [], 0, INTRO
    for m in SECTION_RE.finditer(text):
        body = text[pos : m.start()].strip()
        if body:
            sections.append((current, body))
        level, name = len(m.group(1)), m.group(2)
        stack = [(lv, n) for lv, n in stack if lv < level] + [(level, name)]
        current = " > ".join(n for _, n in stack)
        pos = m.end()
    body = text[pos:].strip()
    if body:
        sections.append((current, body))
    return sections


def chunk_records(text: str, title: str, chunk_size: int, chunk_overlap: int = 0) -> list[Chunk]:
    """구조화 출처(MusicBrainz 수록곡)용: 머리말 + 레코드(줄) 묶음. 줄 중간에서 자르지 않고 중복 길이도 두지 않는다.

    수록곡 한 줄은 '곡 · 크레딧 · 샘플'이 한 덩어리라, 글자 수로 자르면 곡과 크레딧의 연결이 끊긴다.
    중복(overlap)은 같은 곡이 두 청크에 들어가 근거가 중복되게 만들 뿐이라 쓰지 않는다 (chunk_overlap 무시).
    대신 모든 청크에 앨범 · 발매반 머리말을 붙여 어느 앨범의 몇 번 트랙인지 잃지 않게 한다.
    """
    header, _, body = text.partition("\n\n")
    lines = [l for l in body.split("\n") if l.strip()]
    groups, current, size = [], [], 0
    for line in lines:
        if current and size + len(line) > chunk_size:
            groups.append(current)
            current, size = [], 0
        current.append(line)
        size += len(line) + 1
    if current:
        groups.append(current)
    if not groups:
        return [Chunk(index=0, section="개요", content=f"[{title}]\n{header}")]
    chunks = []
    for g in groups:
        first, last = g[0].split(".", 1)[0], g[-1].split(".", 1)[0]
        section = f"트랙 {first}–{last}" if first != last else f"트랙 {first}"
        chunks.append(Chunk(index=len(chunks), section=section, content=f"[{title} > {section}]\n{header}\n\n" + "\n".join(g)))
    return chunks


def chunk_document(text: str, title: str, chunk_size: int, chunk_overlap: int) -> list[Chunk]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", "다. ", " ", ""],
    )
    chunks = []
    for section, body in split_sections(text):
        for piece in splitter.split_text(body):
            chunks.append(Chunk(index=len(chunks), section=section, content=f"[{title} > {section}]\n{piece}"))
    return chunks
