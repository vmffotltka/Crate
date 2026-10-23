"""FastAPI 서버 (F2013). 화면(web/)과 서버를 분리하고, 요청 · 응답 형식은 api/schemas.py 로 정의한다.

엔드포인트
  GET  /api/status             색인 · 키 상태와 질문을 막는 문제 (F2012)
  GET  /api/items?q=           앨범 목록 · 검색
  GET  /api/items/{id}         앨범 상세 + 수집 문서 + 예시 질문
  GET  /api/items/{id}/samples 샘플 계보 (수록곡 → 원곡 → 같은 원곡을 쓴 다른 앨범)
  GET  /api/samples/top        크레이트에서 가장 많이 샘플링된 원곡
  GET  /api/people             아티스트 · 프로듀서 목록     GET /api/people/{id}  인물 페이지 (질문은 /api/ask mode=person)
  GET  /api/featured           오늘의 추천 앨범
  POST /api/ask                질의응답 · 청취 가이드 · 사실 판정 (한 번에 응답)
  POST /api/ask/stream         같은 기능, 진행 상태를 SSE 로 흘려보냄 (event: progress / result / error)
  POST /api/followups          답변 아래 '이어서 물어보기' 질문 칩
  POST /api/verify             근거 검증: 답변 문장마다 인용 근거가 뒷받침하는지
  POST /api/explore            조건 기반 탐색 (F2011)
  POST /api/explore/stream     같은 기능의 SSE 판
  /docs                        스키마 문서 (자동)

실행: uvicorn crate.api.server:app --port 8600   →  http://localhost:8600
"""
import asyncio
import json
import logging
import mimetypes
import queue
import random
import threading
from datetime import date
from typing import Callable

from fastapi import FastAPI, Query
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from crate.api import schemas
from crate.collect import pipeline
from crate.core.config import ROOT
from crate.data_prep import domain
from crate.data_prep.previews import PreviewSource
from crate.service import rag_service as svc
from crate.service import people, recommend, samples

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("hiphoplab.api")

# Windows 는 레지스트리 설정에 따라 .js 를 text/plain 으로 내보내 모듈 스크립트가 막힌다. 명시해 둔다.
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("image/svg+xml", ".svg")

app = FastAPI(
    title="CRATE API",
    description="근거로 말하는 외국 힙합 아카이브 — RAG 질의응답 · 청취 가이드 · 사실 판정 · 조건 탐색",
    version="1.0.0",
)

app.add_middleware(GZipMiddleware, minimum_size=2048)  # 앨범 목록(2,000장) 응답을 압축


@app.middleware("http")
async def revalidate_static(request, call_next):
    """화면 파일(html · js · css)은 매번 서버에 확인하게 한다(ETag 로 바뀌지 않았으면 304).
    Cache-Control 이 없으면 브라우저가 옛 app.js 를 한동안 재사용해, 업데이트한 기능이 보이지 않는다."""
    response = await call_next(request)
    if not request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-cache")
    return response

ERRORS = {"model": schemas.ErrorResponse}
preview_source = PreviewSource()  # 호출 간격을 프로세스 전체에서 지키도록 하나만 둔다


@app.on_event("startup")
def warm_up() -> None:
    """첫 질문이 임베딩 클라이언트 · DB 연결 준비(약 4초)를 떠안지 않도록 미리 데워 둔다(NF2001). 실패해도 무시."""
    def run():
        try:
            from crate.core import llm
            from crate.vectorstore import store
            store.count("meta")
            llm.embeddings().embed_query("warm up")
        except Exception:  # 키가 없거나 DB 가 꺼져 있으면 /api/status 가 안내한다
            pass
    threading.Thread(target=run, daemon=True).start()


# ------------------------------------------------------------------ 변환
def summary(item: dict) -> schemas.ItemSummary:
    return schemas.ItemSummary(
        id=item["id"], title=item["title"], title_ko=item.get("title_ko"), artists=item["artists"],
        year=item.get("year"), genres=(item.get("genres_ko") or item.get("genres") or [])[:5],
        cover=domain.cover_url(item, 250), cover_large=domain.cover_url(item, 500), tags=domain.item_tags(item),
    )


def error(status: int, message: str, kind: str = "error", command: str | None = None) -> JSONResponse:
    return JSONResponse(status_code=status, content=schemas.ErrorResponse(error=message, kind=kind, command=command).model_dump())


def blocked() -> JSONResponse | None:
    issue = svc.blocking_issue(svc.system_status())
    return error(503, issue["message"], issue["kind"], issue["command"]) if issue else None


# ------------------------------------------------------------------ 조회
@app.get("/api/status", response_model=schemas.StatusResponse)
def status():
    s = svc.system_status()
    issue = svc.blocking_issue(s)
    return {**s, "blocking": issue}


@app.get("/api/items", response_model=list[schemas.ItemSummary])
def items(q: str = Query("", max_length=100), limit: int = Query(5000, ge=1, le=5000)):
    key = q.strip().lower()
    found = [
        it for it in domain.load_items()
        if not key or key in " ".join([it["title"], it.get("title_ko") or "", *it["artists"], *it.get("artists_ko", [])]).lower()
    ]
    return [summary(it) for it in sorted(found, key=lambda it: -it["sitelinks"])[:limit]]


@app.get("/api/people", response_model=list[schemas.PersonSummary])
def people_list(q: str = Query("", max_length=100), limit: int = Query(60, ge=1, le=1000)):
    """아티스트 · 프로듀서 목록 (참여 앨범 수 순)."""
    by_id = domain.items_by_id()
    return [{**r, "cover": domain.cover_url(by_id[r["cover_item"]], 250)} for r in people.people(q, limit)]


@app.get("/api/people/{person_id}", response_model=schemas.PersonProfile, responses={404: ERRORS})
def person_detail(person_id: str):
    """인물 1명: 디스코그래피(연도 순) · 프로듀서 참여작 · 자주 함께한 사람 · 인물 위키 문서 · 예시 질문."""
    prof = people.profile(person_id.removeprefix(domain.ENTITY_PREFIX))
    if prof is None:
        return error(404, "인물을 찾을 수 없습니다.", "not_found")
    by_id = domain.items_by_id()
    return {**prof, "as_artist": [summary(by_id[i]) for i in prof["as_artist"]],
            "as_producer": [summary(by_id[i]) for i in prof["as_producer"]]}


@app.get("/api/tags", response_model=list[schemas.TagInfo])
def tags():
    """크레이트 분류 칩: 스타일(갱스터 · 트랩 …) · 지역(동부 · 서부 …)과 앨범 수."""
    return domain.tag_catalog(domain.load_items())


@app.get("/api/collection")
def collection():
    """컬렉션 현황: 색인 · 수집 문서 · 출처별 구성 · 미리듣기 · 커버 · 진행 중인 수집 작업 · 설정 · 데이터 출처."""
    from crate.service.collection_stats import collection_stats

    return collection_stats()


@app.get("/api/featured", response_model=list[schemas.ItemSummary])
def featured(k: int = Query(6, ge=1, le=12)):
    pool = sorted(domain.load_items(), key=lambda it: -it["sitelinks"])[:120]
    return [summary(it) for it in random.Random(date.today().toordinal()).sample(pool, k=min(k, len(pool)))]


@app.get("/api/items/{item_id}", response_model=schemas.ItemDetail, responses={404: ERRORS})
def item_detail(item_id: str):
    by_id = domain.items_by_id()
    item = by_id.get(item_id)
    if not item:
        return error(404, "앨범을 찾을 수 없습니다.", "not_found")
    same = [it for it in by_id.values() if it["id"] != item_id and set(it["artists"]) & set(item["artists"])]
    return {
        **summary(item).model_dump(),
        "album_type": item.get("album_type", "album"),
        "labels": item.get("labels", []),
        "producers": item.get("producers", []),
        "artist_ids": item.get("artist_ids") or [], "producer_ids": item.get("producer_ids") or [],
        "urls": item["urls"],
        "collected": [
            {"doc_id": d["doc_id"], "title": d["title"], "url": d["url"], "lang": d.get("lang", ""),
             "source_type": d.get("source_type", "wikipedia"), "own": d.get("own", False),
             "chunks": d["chunks"], "query": d["query"]}
            for d in pipeline.collected_documents(item_id)
        ],
        "suggestions": {m: [s.format(title=item["title"]) for s in v] for m, v in domain.SUGGESTIONS.items()},
        "same_artist": [summary(it) for it in sorted(same, key=lambda x: x.get("year") or 0)[:6]],
    }


@app.get("/api/items/{item_id}/recommend", response_model=list[schemas.Recommendation], responses={404: ERRORS})
def item_recommend(item_id: str, k: int = Query(6, ge=1, le=12)):
    """'이 앨범이 좋았다면': 같은 프로듀서 · 같은 샘플 원곡 · 같은 스타일 · 지역 · 연대로 고른 앨범과 그 이유."""
    by_id = domain.items_by_id()
    if item_id not in by_id:
        return error(404, "앨범을 찾을 수 없습니다.", "not_found")
    return [{"item": summary(by_id[r["item_id"]]), "score": r["score"], "reasons": r["reasons"]} for r in recommend.recommend(item_id, k)]


@app.get("/api/items/{item_id}/samples", response_model=schemas.LineageResponse, responses={404: ERRORS})
def item_samples(item_id: str):
    """샘플 계보: 수록곡 → 샘플 원곡 → 같은 원곡을 쓴 크레이트 속 다른 앨범 (MusicBrainz 샘플 관계)."""
    by_id = domain.items_by_id()
    if item_id not in by_id:
        return error(404, "앨범을 찾을 수 없습니다.", "not_found")
    data = samples.lineage(item_id)
    if data is None:
        return {"item_id": item_id, "available": False}
    for t in data["tracks"]:
        for s in t["samples"]:
            s["shared"] = [{"item": summary(by_id[u["item_id"]]), "track": u["track"]} for u in s["shared"] if u["item_id"] in by_id]
    return {**data, "available": True}


@app.get("/api/samples/original", response_model=schemas.SampleOriginalPage, responses={404: ERRORS})
def sample_original(key: str = Query(..., max_length=300)):
    """샘플 원곡 1곡: 크레이트에서 그 원곡을 쓴 곡 전체 (발매 연도 순). 질문은 /api/ask mode=sample, item_id=key."""
    o = samples.original(key)
    if o is None:
        return error(404, "샘플 원곡을 찾을 수 없습니다.", "not_found")
    by_id = domain.items_by_id()
    return {**o, "uses": [{"item": summary(by_id[u["item_id"]]), "track": u["track"], "producers": u["producers"], "year": u["year"]}
                          for u in o["uses"] if u["item_id"] in by_id]}


@app.get("/api/samples/top", response_model=schemas.TopOriginalsResponse)
def samples_top(limit: int = Query(15, ge=1, le=50)):
    """크레이트에서 가장 많은 앨범이 샘플링한 원곡."""
    by_id = domain.items_by_id()
    data = samples.top_originals(limit)
    for o in data["originals"]:
        o["uses"] = [{"item": summary(by_id[u["item_id"]]), "track": u["track"]} for u in o["uses"] if u["item_id"] in by_id]
    return data


@app.get("/api/items/{item_id}/previews", response_model=schemas.PreviewsResponse, responses={404: ERRORS, 502: ERRORS})
def previews(item_id: str):
    """수록곡 30초 미리듣기 (iTunes). 처음 여는 앨범은 찾는 데 몇 초 걸리고, 이후엔 캐시에서 바로 나온다."""
    item = domain.items_by_id().get(item_id)
    if not item:
        return error(404, "앨범을 찾을 수 없습니다.", "not_found")
    try:
        return preview_source.get(item)
    except Exception:
        log.exception("미리듣기 조회 실패")
        return error(502, "미리듣기를 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.")


# ------------------------------------------------------------------ 질의 · 탐색
Emit = Callable[[str, dict], None]


def invalid_ask(req: schemas.AskRequest) -> JSONResponse | None:
    by_id = domain.items_by_id()
    if req.mode == "person":
        if req.item_id.removeprefix(domain.ENTITY_PREFIX) not in domain.people_index():
            return error(404, "인물을 찾을 수 없습니다.", "not_found")
        return None
    if req.mode == "sample":
        found = samples.original(req.item_id.removeprefix(domain.SAMPLE_PREFIX))
        return None if found else error(404, "샘플 원곡을 찾을 수 없습니다.", "not_found")
    if req.item_id not in by_id:
        return error(404, "앨범을 찾을 수 없습니다.", "not_found")
    if req.mode == "compare" and (req.compare_with not in by_id or req.compare_with == req.item_id):
        return error(422, "비교할 다른 앨범을 골라 주세요.", "bad_request")
    return None


def run_ask(req: schemas.AskRequest, emit: Emit | None = None) -> dict:
    history = [t.model_dump() for t in req.history]
    extra = {"history": history, "compare_with": req.compare_with, "use_cache": not req.fresh}
    if emit is None:
        return svc.ask(req.item_id, req.question, req.mode, top_k=req.top_k, search_type=req.search_type, **extra)
    return svc.ask(
        req.item_id, req.question, req.mode, top_k=req.top_k, search_type=req.search_type, **extra,
        progress=lambda m: emit("progress", {"message": m}),
        on_evidence=lambda ev: emit("evidence", {"evidence": ev}),   # 답변보다 먼저: 스트리밍 중에도 근거 호버 가능
        on_token=lambda t: emit("token", {"text": t}),               # 답변을 생성되는 대로
    )


@app.post("/api/ask", response_model=schemas.AskResponse, responses={404: ERRORS, 503: ERRORS, 500: ERRORS})
def ask(req: schemas.AskRequest):
    if (resp := blocked()) is not None:
        return resp
    if (resp := invalid_ask(req)) is not None:
        return resp
    try:
        return run_ask(req)
    except Exception as exc:
        return error(500, svc.user_message(exc))


@app.post("/api/followups", response_model=schemas.FollowupResponse, responses={404: ERRORS, 503: ERRORS})
def followups(req: schemas.FollowupRequest):
    """답변이 끝난 뒤 화면이 따로 부른다(답변 표시를 늦추지 않도록). 실패하면 빈 목록."""
    if (resp := blocked()) is not None:
        return resp
    if svc.subject_title(req.item_id) is None:
        return error(404, "앨범을 찾을 수 없습니다.", "not_found")
    return {"followups": svc.followups(req.item_id, req.question, req.answer, req.evidence_titles)}


@app.post("/api/verify", response_model=schemas.VerifyResponse, responses={503: ERRORS})
def verify(req: schemas.VerifyRequest):
    """근거 검증: 답변 문장마다 인용 근거가 실제로 뒷받침하는지 판정한다. 답변이 끝난 뒤 화면이 따로 부른다."""
    if (resp := blocked()) is not None:
        return resp
    return svc.verify_answer(req.answer, [e.model_dump() for e in req.evidence])


@app.post("/api/explore", response_model=schemas.ExploreResponse, responses={503: ERRORS, 500: ERRORS})
def explore(req: schemas.ExploreRequest):
    if (resp := blocked()) is not None:
        return resp
    try:
        return explore_payload(svc.explore(req.condition))
    except Exception as exc:
        return error(500, svc.user_message(exc))


def explore_payload(r: dict) -> dict:
    by_id = domain.items_by_id()
    return {**r, "picks": [{"item": summary(by_id[p["item_id"]]), "reason": p["reason"]} for p in r["picks"] if p["item_id"] in by_id]}


# ------------------------------------------------------------------ SSE
def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def stream(work: Callable[[Emit], dict]) -> StreamingResponse:
    """작업을 스레드에서 돌리며 중간 이벤트(progress · evidence · token)를 SSE 로 흘려보내고, 끝나면 result 를 보낸다."""
    q: queue.Queue = queue.Queue()

    def runner():
        try:
            q.put(("result", work(lambda event, data: q.put((event, data)))))
        except Exception as exc:
            q.put(("error", {"error": svc.user_message(exc), "kind": "retryable" if svc.is_transient(exc) else "error"}))
        finally:
            q.put(None)

    threading.Thread(target=runner, daemon=True).start()

    async def events():
        while (msg := await asyncio.to_thread(q.get)) is not None:
            yield sse(*msg)

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.post("/api/ask/stream", responses={404: ERRORS, 503: ERRORS})
def ask_stream(req: schemas.AskRequest):
    if (resp := blocked()) is not None:
        return resp
    if (resp := invalid_ask(req)) is not None:
        return resp
    return stream(lambda emit: schemas.AskResponse(**run_ask(req, emit)).model_dump())


@app.post("/api/explore/stream", responses={503: ERRORS})
def explore_stream(req: schemas.ExploreRequest):
    if (resp := blocked()) is not None:
        return resp
    return stream(lambda emit: schemas.ExploreResponse(
        **explore_payload(svc.explore(req.condition, lambda m: emit("progress", {"message": m})))).model_dump())


# 화면(apps/web 정적 파일)은 API 뒤에 마운트한다.
app.mount("/", StaticFiles(directory=ROOT / "apps" / "web", html=True), name="web")
