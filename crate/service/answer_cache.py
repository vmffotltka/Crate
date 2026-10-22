"""같은 질문 답변 캐시.

이전 대화 없이 같은 대상(앨범 · 인물 · 원곡)에 같은 질문을 같은 설정으로 다시 하면, 앞서 만든 답변과 근거를 그대로 돌려준다.
LLM 을 다시 부르지 않으므로 즉시 나오고 비용이 들지 않는다. 답이 달라질 수 있는 조건은 모두 키에 넣는다.
  - 대상 · 모드 · 질문(공백 · 끝 물음표 정리) · 비교 대상 · Top-k · 검색 방식
  - 모델 설정 · 프롬프트 · 검색 설정 (settings.json · prompts.py 내용의 해시)
  - 그 대상에 색인된 문서 목록 — 문서가 새로 수집되면 키가 바뀌어 다시 생성한다
이전 대화가 있는 질문은 지시어 풀이 결과가 대화마다 달라 캐시하지 않는다.
캐시는 벡터 DB 폴더(chroma_db/answer_cache)에 둔다 — 그 DB 의 문서로 만든 답변이므로 DB 와 함께 다닌다.
"""
import hashlib
import json
import logging
import os
import re
from functools import lru_cache
from pathlib import Path

from crate.core.config import ROOT, path, settings

log = logging.getLogger("hiphoplab")
SPACES = re.compile(r"\s+")


def enabled() -> bool:
    return bool(settings().get("cache", {}).get("answers", True))


def cache_dir() -> Path:
    return path("chroma_dir") / "answer_cache"


@lru_cache(maxsize=1)
def _version() -> str:
    h = hashlib.sha1()
    for p in (ROOT / "config" / "settings.json", ROOT / "crate" / "data_prep" / "prompts.py"):
        h.update(p.read_bytes())
    return h.hexdigest()[:12]


def normalize(question: str) -> str:
    return SPACES.sub(" ", question).strip().rstrip("?？ ").lower()


def _docs_signature(scopes: list[str]) -> list:
    from crate.collect import pipeline

    out = []
    for scope in scopes:
        docs = pipeline.collect_log().docs(scope)
        out.append([scope, sorted((k, v.get("chunks")) for k, v in docs.items())])
    return out


def key(scope_ids: list[str], mode: str, question: str, compare_with: str | None, top_k: int | None,
        search_type: str | None) -> str:
    r = settings()["retrieval"]
    payload = {
        "v": _version(), "mode": mode, "q": normalize(question), "with": compare_with or "",
        "k": top_k or r["top_k"], "st": search_type or r["search_type"], "docs": _docs_signature(scope_ids),
    }
    return hashlib.sha1(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def get(k: str) -> dict | None:
    p = cache_dir() / f"{k}.json"
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def put(k: str, result: dict) -> None:
    d = cache_dir()
    try:
        d.mkdir(parents=True, exist_ok=True)
        tmp = d / f"{k}.{os.getpid()}.tmp"
        tmp.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
        tmp.replace(d / f"{k}.json")
    except OSError as e:   # 캐시 저장 실패는 답변에 영향을 주지 않는다
        log.warning("answer cache write failed: %s", type(e).__name__)


def clear() -> int:
    n = 0
    for p in cache_dir().glob("*.json"):
        p.unlink(missing_ok=True)
        n += 1
    return n
