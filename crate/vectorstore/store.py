"""Chroma 컬렉션 생성 · 조회.

컬렉션은 두 개로 나눈다.
- meta: 항목 메타데이터, 항목당 1청크, 청크 ID = 항목 ID (재색인해도 덮어쓰기만 일어남)
- docs: 외부 문서 청크, 청크 ID = "항목ID:문서ID:순번" (여러 항목이 같은 문서를 모아도 충돌 없음)
"""
import os
from functools import lru_cache
from typing import Literal

import chromadb

from crate.core import llm
from crate.core.config import path, settings

Kind = Literal["meta", "docs"]


@lru_cache(maxsize=1)
def client() -> chromadb.ClientAPI:
    """CHROMA_HOST 가 있으면 Chroma 서버에, 없으면 로컬 폴더(chroma_db)에 직접 붙는다.

    로컬 모드는 프로세스마다 벡터 색인을 메모리에 따로 들고 있어, 여러 프로세스(앱 서버 · 일괄 수집기)가
    같은 폴더를 동시에 쓰면 색인이 어긋난다("Error finding id"). 둘 이상을 함께 돌릴 때는 서버 모드를 쓴다:
        chroma run --path chroma_db --port 8001   +   .env 에 CHROMA_HOST=localhost, CHROMA_PORT=8001
    """
    host = os.getenv("CHROMA_HOST", "").strip()
    if host:
        return chromadb.HttpClient(host=host, port=int(os.getenv("CHROMA_PORT", "8001")))
    p = path("chroma_dir")
    p.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(p))


def healthy() -> bool:
    """벡터 DB 에 붙을 수 있는지 (서버 모드에서 서버가 꺼져 있으면 False)."""
    try:
        client().heartbeat()
        return True
    except Exception:
        return False


def reset(kind: Kind) -> None:
    """컬렉션을 통째로 지운다 (재구축용). 다음 store() 호출 때 새로 만든다."""
    try:
        client().delete_collection(collection_name(kind))
    except Exception:
        pass
    store.cache_clear()


def collection_name(kind: Kind) -> str:
    return settings()["collections"][kind]


def raw_collection(kind: Kind):
    """임베딩 없이 쓰는 chromadb 컬렉션 (건수 · ID 조회 · 삭제). 없으면 None."""
    try:
        return client().get_collection(collection_name(kind))
    except Exception:  # 컬렉션 없음
        return None


def count(kind: Kind, where: dict | None = None) -> int:
    """색인 건수. API 키 없이도 확인할 수 있어야 하므로 임베딩 없이 chromadb 로 직접 센다."""
    col = raw_collection(kind)
    if col is None:
        return 0
    if where is None:
        return col.count()
    return len(col.get(where=where, include=[])["ids"])


def get_by_ids(kind: Kind, ids: list[str]) -> list[dict]:
    """ID 로 청크 조회 (검색 없이 항상 넣는 항목 메타데이터 청크용)."""
    col = raw_collection(kind)
    if col is None or not ids:
        return []
    res = col.get(ids=ids, include=["documents", "metadatas"])
    return [
        {"id": i, "content": d, "metadata": m or {}}
        for i, d, m in zip(res["ids"], res["documents"], res["metadatas"])
    ]


def delete_where(kind: Kind, where: dict) -> None:
    col = raw_collection(kind)
    if col is not None:
        col.delete(where=where)


@lru_cache(maxsize=2)
def store(kind: Kind):
    from langchain_chroma import Chroma

    return Chroma(
        client=client(),
        collection_name=collection_name(kind),
        embedding_function=llm.embeddings(),
        collection_metadata={"hnsw:space": "cosine"},
    )
