"""LLM · 임베딩 클라이언트 생성. 키가 없으면 안내 가능한 예외를 던진다 (F2012).

다른 모듈은 `from core import llm` 후 `llm.chat_model(...)`, `llm.embeddings()` 로 부른다.
(테스트에서 이 두 함수를 가짜 모델로 바꿔 끼울 수 있게 하기 위함)
"""
import json
import re
from functools import lru_cache

from crate.core.config import secrets, settings


class MissingApiKeyError(RuntimeError):
    """API 키 누락. UI 는 이 예외를 잡아 안내 문구만 보여준다 (NF2004: 키 · 추적 정보 비노출)."""

    USER_MESSAGE = "API 키가 설정되지 않았습니다. 프로젝트 루트의 .env 파일에 OPENAI_API_KEY 를 넣어 주세요."

    def __init__(self) -> None:
        super().__init__(self.USER_MESSAGE)


def require_api_key() -> None:
    if not secrets().has_api_key:
        raise MissingApiKeyError()


def _client_kwargs() -> dict:
    s = secrets()
    kwargs = {"api_key": s.openai_api_key}
    if s.openai_base_url:
        kwargs["base_url"] = s.openai_base_url
    return kwargs


@lru_cache(maxsize=1)
def embeddings():
    require_api_key()
    from langchain_openai import OpenAIEmbeddings

    return OpenAIEmbeddings(model=settings()["llm"]["embedding_model"], **_client_kwargs())


def model_name(role: str = "default") -> str:
    models = settings()["llm"]["models"]
    return models.get(role) or models["default"]


@lru_cache(maxsize=8)
def chat_model(role: str = "default"):
    """역할(query/select/answer)별 채팅 모델. temperature 가 null 이면 보내지 않는다(추론형 모델 호환)."""
    require_api_key()
    from langchain_openai import ChatOpenAI

    kwargs = _client_kwargs()
    temperature = settings()["llm"].get("temperature")
    if temperature is not None:
        kwargs["temperature"] = temperature
    # 검색어 추출 · 후보 선별처럼 짧은 구조화 출력은 추론을 끄면 품질은 같고 5배 이상 빠르다(NF2001)
    effort = (settings()["llm"].get("reasoning_effort") or {}).get(role)
    if effort:
        kwargs["reasoning_effort"] = effort
    return ChatOpenAI(model=model_name(role), **kwargs)


def parse_json(text: str):
    """LLM 출력에서 JSON 을 꺼낸다. 코드펜스나 앞뒤 설명이 붙어 있어도 첫 JSON 덩어리를 읽는다.
    실패하면 ValueError."""
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.S)
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        pass
    starts = [i for i in (t.find("["), t.find("{")) if i >= 0]
    if starts:
        start = min(starts)
        end = t.rfind("]" if t[start] == "[" else "}")
        if end > start:
            try:
                return json.loads(t[start : end + 1])
            except json.JSONDecodeError:
                pass
    raise ValueError("JSON 파싱 실패")
