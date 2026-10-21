"""실행 설정 로드.

- 비밀값(API 키, 엔드포인트, 연락처)은 .env 환경변수에서 읽는다 (NF2003).
- 청크 크기 · 중복 길이 · Top-k · 검색 방식 · 모델명은 config/settings.json 에서 읽는다 (F2005, F2006).
  같은 키를 환경변수로 덮어쓸 수 있다: 예) RAG_CHUNKING__CHUNK_SIZE=500
"""
import json
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]  # 프로젝트 루트 (crate/core/config.py 기준 두 단계 위)
SETTINGS_PATH = Path(os.getenv("RAG_SETTINGS", ROOT / "config" / "settings.json"))
ENV_PREFIX = "RAG_"

load_dotenv(ROOT / ".env")


def _apply_env_overrides(settings: dict) -> dict:
    for key, raw in os.environ.items():
        if not key.startswith(ENV_PREFIX) or "__" not in key:
            continue
        section, _, name = key[len(ENV_PREFIX):].lower().partition("__")
        if section in settings and name in settings[section]:
            settings[section][name] = _coerce(raw, settings[section][name])
    return settings


def _coerce(raw: str, current):
    if isinstance(current, bool):
        return raw.strip().lower() in ("1", "true", "yes")
    if isinstance(current, (list, dict)):
        return json.loads(raw)
    return type(current)(raw)


@dataclass(frozen=True)
class Secrets:
    openai_api_key: str
    openai_base_url: str | None

    @property
    def has_api_key(self) -> bool:
        return bool(self.openai_api_key)


@lru_cache(maxsize=1)
def settings() -> dict:
    data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
    return _apply_env_overrides(data)


def secrets() -> Secrets:
    return Secrets(
        openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
        openai_base_url=os.getenv("OPENAI_BASE_URL", "").strip() or None,
    )


def path(name: str) -> Path:
    """settings.paths 의 상대 경로를 프로젝트 루트 기준 절대 경로로."""
    return ROOT / settings()["paths"][name]
