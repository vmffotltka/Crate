"""평가 스크립트 공통: 질문 세트 로드, 앨범 찾기, 결과 폴더."""
import json
from pathlib import Path

from crate.core.config import ROOT
from crate.data_prep import domain

QUESTIONS = ROOT / "evaluation" / "questions.json"
OUT_DIR = ROOT / "docs" / "eval"


def load_questions(ids: list[str] | None = None) -> list[dict]:
    qs = json.loads(QUESTIONS.read_text(encoding="utf-8"))["questions"]
    return [q for q in qs if not ids or q["id"] in ids]


def find_item(key: str) -> dict:
    """ID 또는 제목(완전 일치 우선, 없으면 부분 일치)으로 앨범을 찾는다."""
    items = domain.load_items()
    for it in items:
        if key in (it["id"], it["title"]):
            return it
    for it in items:
        if key.lower() in it["title"].lower():
            return it
    raise SystemExit(f"앨범을 찾을 수 없습니다: {key}")


def out_path(name: str) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    return OUT_DIR / name


def md_cell(text: str, limit: int | None = None) -> str:
    t = (text or "").replace("|", "\\|").replace("\n", "<br>")
    return t if limit is None or len(t) <= limit else t[:limit] + "…"
