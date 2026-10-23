"""FastAPI 서버 계약 테스트 (F2013). 가짜 LLM · 임베딩으로 프로세스 안에서 돈다 (API 키 불필요).

실행: python -m tests.smoke_offline && python -m tests.api_test
"""
import json
import os
import sys

import tests.demo_server  # noqa: F401  가짜 LLM · 임베딩 · 테스트용 Chroma

from fastapi.testclient import TestClient  # noqa: E402

from crate.api import schemas  # noqa: E402
from crate.api.server import app  # noqa: E402
from crate.data_prep import domain  # noqa: E402

failures: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))
    if not ok:
        failures.append(name)


def sse_events(text: str) -> list[tuple[str, dict]]:
    out = []
    for block in text.split("\n\n"):
        if block.strip():
            lines = dict(line.split(": ", 1) for line in block.split("\n"))
            out.append((lines["event"], json.loads(lines["data"])))
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    from crate.service import answer_cache
    answer_cache.clear()   # 테스트용 DB 의 답변 캐시 — 지난 실행 결과가 남지 않게
    c = TestClient(app)

    print("\n[조회]")
    r = c.get("/api/status")
    check("status 200 · 스키마", r.status_code == 200 and schemas.StatusResponse(**r.json()) is not None)
    r = c.get("/api/items", params={"q": "nas", "limit": 5})
    check("앨범 검색", r.status_code == 200 and r.json()[0]["title"] == "Illmatic", str([x["title"] for x in r.json()]))
    r = c.get("/api/items/Q847541")
    d = r.json()
    check("앨범 상세 · 예시 질문 4모드", r.status_code == 200 and set(d["suggestions"]) == {"qa", "guide", "factcheck", "compare"})
    r = c.get("/api/items/Q0")
    check("없는 앨범 404 · 안내 문구", r.status_code == 404 and r.json()["kind"] == "not_found")
    check("featured 6건", len(c.get("/api/featured").json()) == 6)

    print("\n[미리듣기]")
    r = c.get("/api/items/Q847541/previews")
    p = r.json()
    check("미리듣기 200 · 스키마", r.status_code == 200 and schemas.PreviewsResponse(**p) is not None)
    check("원판 앨범 매칭 · 수록곡", p["available"] and p["album"]["name"] == "Illmatic" and len(p["tracks"]) >= 9,
          f"{p['album']['name'] if p['album'] else '-'} · {len(p['tracks'])}곡")
    check("미리듣기 URL · Apple 출처 표기", all(t["preview_url"].startswith("https://") for t in p["tracks"]) and "Apple" in p["attribution"])
    check("없는 앨범 미리듣기 404", c.get("/api/items/Q0/previews").status_code == 404)

    print("\n[크레이트 분류 · 이어서 물어보기]")
    r = c.get("/api/tags")
    check("분류 목록 200 · 스키마", r.status_code == 200 and all(schemas.TagInfo(**t) for t in r.json()) and len(r.json()) == 12)
    ill = next(x for x in c.get("/api/items?q=Illmatic").json() if x["id"] == "Q847541")
    check("앨범 요약에 분류 키", {"east", "boombap"} <= set(ill["tags"]), str(ill["tags"]))
    r = c.post("/api/followups", json={"item_id": "Q847541", "question": "제목의 뜻은?", "answer": "일매틱 아이스를 가리킨다 [근거 3]",
                                       "evidence_titles": ["Illmatic > Recording"]})
    check("이어서 물어보기 200 · 목록", r.status_code == 200 and isinstance(r.json()["followups"], list))
    check("이어서 물어보기: 없는 앨범 404", c.post("/api/followups", json={"item_id": "Q0", "question": "x", "answer": "y"}).status_code == 404)

    r = c.post("/api/verify", json={"answer": "DJ 프리미어가 만들었습니다.[근거 1]", "evidence": [{"n": 1, "title": "x", "content": "DJ Premier produced it."}]})
    check("근거 검증 200 · 스키마", r.status_code == 200 and schemas.VerifyResponse(**r.json()) is not None)

    print("\n[아티스트 · 샘플 원곡]")
    r = c.get("/api/people?limit=5")
    check("인물 목록 200 · 스키마", r.status_code == 200 and len([schemas.PersonSummary(**x) for x in r.json()]) == 5)
    r = c.get("/api/people/Q194220")
    body = r.json()
    check("인물 페이지 200 · 디스코그래피 발매 순", r.status_code == 200 and schemas.PersonProfile(**body)
          and [a["year"] or 9999 for a in body["as_artist"]] == sorted(a["year"] or 9999 for a in body["as_artist"]), body.get("name"))
    check("없는 인물 404", c.get("/api/people/Q0").status_code == 404)
    r = c.post("/api/ask", json={"item_id": "E:Q194220", "mode": "person", "question": "커리어는?"})
    check("인물 질문 200 · 인물 문서 근거", r.status_code == 200 and r.json()["mode"] == "person", str(r.status_code))
    key = c.get("/api/samples/top?limit=1").json()["originals"][0]["key"]
    r = c.get("/api/samples/original", params={"key": key})
    check("샘플 원곡 페이지 200 · 쓴 곡 목록", r.status_code == 200 and schemas.SampleOriginalPage(**r.json()).uses)
    check("없는 원곡 404", c.get("/api/samples/original", params={"key": "x – y"}).status_code == 404)
    r = c.post("/api/ask", json={"item_id": key, "mode": "sample", "question": ""})
    check("샘플 질문 200 (빈 질문 → 기본 질문)", r.status_code == 200 and r.json()["mode"] == "sample", str(r.status_code))

    print("\n[샘플 계보]")
    r = c.get("/api/items/Q847541/samples")
    body = r.json()
    check("샘플 계보 200 · 스키마", r.status_code == 200 and schemas.LineageResponse(**body) and body["available"])
    shared = [u for t in body["tracks"] for s in t["samples"] for u in s["shared"]]
    check("같은 원곡을 쓴 다른 앨범은 요약 카드로", bool(shared) and all(u["item"]["id"] != "Q847541" for u in shared), str(len(shared)))
    check("없는 앨범 샘플 계보 404", c.get("/api/items/Q0/samples").status_code == 404)

    print("\n[이 앨범이 좋았다면]")
    r = c.get("/api/items/Q847541/recommend")
    body = r.json()
    rows = [schemas.Recommendation(**x) for x in body] if r.status_code == 200 else []
    illmatic = domain.items_by_id()["Q847541"]
    check("추천 200 · 스키마 · 이유 포함", len(rows) >= 3 and all(x.reasons for x in rows), str(r.status_code))
    check("같은 아티스트 · 자기 자신 제외",
          all(x.item.id != "Q847541" and not set(x.item.artists) & set(illmatic["artists"]) for x in rows))
    check("한 아티스트당 한 장", len({tuple(x.item.artists) for x in rows}) == len(rows))
    check("없는 앨범 추천 404", c.get("/api/items/Q0/recommend").status_code == 404)
    r = c.get("/api/samples/top?limit=5")
    check("가장 많이 샘플링된 원곡 200", r.status_code == 200 and len(schemas.TopOriginalsResponse(**r.json()).originals) == 5)

    print("\n[질의]")
    r = c.post("/api/ask", json={"item_id": "Q847541", "question": "", "mode": "qa"})
    check("빈 질문 422", r.status_code == 422)
    r = c.post("/api/ask", json={"item_id": "Q847541", "question": "x", "mode": "rap"})
    check("잘못된 모드 422", r.status_code == 422)
    r = c.post("/api/ask", json={"item_id": "Q847541", "question": "", "mode": "compare"})
    check("비교: 두 번째 앨범 없으면 422 · 안내", r.status_code == 422 and "비교할 다른 앨범" in r.json()["error"])
    r = c.post("/api/ask", json={"item_id": "Q847541", "question": "", "mode": "compare", "compare_with": "Q847541"})
    check("비교: 같은 앨범끼리는 422", r.status_code == 422)
    r = c.post("/api/ask", json={"item_id": "Q847541", "question": "", "mode": "compare", "compare_with": "Q529999"})
    body = r.json()
    metas = [e["chunk_id"] for e in body.get("evidence", []) if e["source_type"] == "meta"]
    check("비교: 빈 질문 허용 · 두 앨범 메타데이터가 근거 1 · 2번",
          r.status_code == 200 and metas[:2] == ["Q847541", "Q529999"] and body["retrieval"]["compare_with"] == "Q529999", str(metas))
    too_long = [{"role": "user", "text": "질문"}] * 13
    r = c.post("/api/ask", json={"item_id": "Q847541", "question": "그 사람은?", "mode": "qa", "history": too_long})
    check("이전 대화 13개 이상 422", r.status_code == 422)
    r = c.post("/api/ask", json={"item_id": "Q847541", "question": "x", "mode": "qa", "history": [{"role": "system", "text": "x"}]})
    check("이전 대화 role 검증 422", r.status_code == 422)
    r = c.post("/api/ask", json={"item_id": "Q847541", "question": "그 사람의 다른 곡은?", "mode": "qa",
                                 "history": [{"role": "user", "text": "N.Y. State of Mind 프로듀서는?"},
                                             {"role": "assistant", "text": "DJ 프리미어입니다.[근거 2]"}]})
    check("이전 대화와 함께 질문 200", r.status_code == 200 and "standalone" in r.json()["retrieval"])
    r = c.post("/api/ask", json={"item_id": "Q847541", "question": "N.Y. State of Mind 프로듀서는?", "mode": "qa", "top_k": 4, "search_type": "mmr"})
    body = r.json()
    check("ask 200 · 응답 스키마", r.status_code == 200 and schemas.AskResponse(**body) is not None)
    check("요청한 검색 설정 반영", {k: body["retrieval"][k] for k in ("top_k", "search_type")} == {"top_k": 4, "search_type": "mmr"},
          str(body["retrieval"]))
    check("인용된 근거만 cited", {e["n"] for e in body["cited"]} <= {e["n"] for e in body["evidence"]} and len(body["cited"]) == 3)

    with c.stream("POST", "/api/ask/stream", json={"item_id": "Q847541", "question": "Illmatic은 첫 주 1위로 데뷔했다", "mode": "factcheck"}) as s:
        ctype = s.headers["content-type"]
        events = sse_events("".join(s.iter_text()))
    kinds = [e for e, _ in events]
    check("SSE content-type", ctype.startswith("text/event-stream"), ctype)
    check("SSE progress → result 순서", kinds[-1] == "result" and "progress" in kinds[:-1], str(kinds))
    result = events[-1][1]
    check("사실 판정 결과 verdict", result["verdict"] == "거짓", str(result["verdict"]))

    print("\n[같은 질문 답변 캐시]")
    q = {"item_id": "Q847541", "question": "N.Y. State of Mind 프로듀서는?", "mode": "qa", "top_k": 4, "search_type": "mmr"}
    again = c.post("/api/ask", json={**q, "question": "  N.Y. State of Mind 프로듀서는  "}).json()
    check("같은 질문(공백 · 물음표 차이) → 저장된 답변", again.get("cached") is True and again["answer"] == body["answer"]
          and [e["n"] for e in again["cited"]] == [e["n"] for e in body["cited"]], str(again.get("cached")))
    check("저장된 답변은 수집 내역을 비우고 안내", not again["collect"]["indexed"] and any("저장된 답변" in n for n in again["collect"]["notes"]))
    check("검색 설정이 다르면 새로 생성", c.post("/api/ask", json={**q, "top_k": 6}).json().get("cached") is False)
    check("fresh=true → 새로 생성", c.post("/api/ask", json={**q, "fresh": True}).json().get("cached") is False)
    with c.stream("POST", "/api/ask/stream", json=q) as s:
        events = sse_events("".join(s.iter_text()))
    kinds = [e for e, _ in events]
    check("저장된 답변도 SSE evidence → token → result 로 흘려보냄",
          "evidence" in kinds and "token" in kinds and kinds[-1] == "result" and events[-1][1]["cached"], str(kinds[:6]))
    hist = c.post("/api/ask", json={**q, "history": [{"role": "user", "text": "Illmatic 은 어떤 앨범?"}]}).json()
    check("이전 대화가 있으면 캐시하지 않음", hist.get("cached") is False)

    print("\n[탐색]")
    with c.stream("POST", "/api/explore/stream", json={"condition": "90년대 이스트코스트 붐뱁"}) as s:
        events = sse_events("".join(s.iter_text()))
    r = events[-1][1]
    check("explore SSE 결과 스키마", events[-1][0] == "result" and schemas.ExploreResponse(**r) is not None)
    check("탐색 결과는 후보 안에서만", 0 < len(r["picks"]) <= r["candidates"], f"{len(r['picks'])}/{r['candidates']}")

    print("\n[막힘 · 오류 안내]")
    key = os.environ.pop("OPENAI_API_KEY")
    r = c.post("/api/ask", json={"item_id": "Q847541", "question": "x", "mode": "qa"})
    check("키 없음 503 · kind=no_key", r.status_code == 503 and r.json()["kind"] == "no_key", r.json()["error"])
    check("status 에 blocking 표시", c.get("/api/status").json()["blocking"]["kind"] == "no_key")
    os.environ["OPENAI_API_KEY"] = key

    from crate.core import llm

    original = llm.chat_model

    class Boom:
        def invoke(self, _):
            raise RuntimeError("secret-internal-detail sk-123")

    llm.chat_model = lambda role="default": Boom()
    r = c.post("/api/ask", json={"item_id": "Q847541", "question": "x", "mode": "qa"})
    text = r.text
    check("내부 오류는 500 · 안내 문구만", r.status_code == 500 and "secret" not in text and "sk-123" not in text and "Traceback" not in text, r.json()["error"])

    import httpx
    import openai

    def sse_error(exc):
        class Flaky:
            def invoke(self, _):
                raise exc
        llm.chat_model = lambda role="default": Flaky()
        with c.stream("POST", "/api/ask/stream", json={"item_id": "Q847541", "question": "연결 테스트 질문", "mode": "qa", "fresh": True}) as s:
            ev = sse_events("".join(s.iter_text()))
        return ev[-1] if ev else ("", {})

    kind, data = sse_error(openai.APIConnectionError(request=httpx.Request("POST", "http://x")))
    check("연결 오류 → SSE error · kind=retryable · 다시 시도 안내", kind == "error" and data.get("kind") == "retryable" and "다시 시도" in data.get("error", ""), str(data))
    kind, data = sse_error(RuntimeError("boom"))
    check("그 밖의 오류 → kind=error (자동 재시도 안 함)", kind == "error" and data.get("kind") == "error", str(data))
    llm.chat_model = original

    print("\n[화면 정적 파일]")
    for path, kind in (("/", "text/html"), ("/app.js", "text/javascript"), ("/styles.css", "text/css")):
        r = c.get(path)
        check(f"{path} → {kind}", r.status_code == 200 and r.headers["content-type"].startswith(kind), r.headers["content-type"])
    check("OpenAPI 문서", c.get("/openapi.json").status_code == 200)

    print(f"\n결과: {'모두 통과' if not failures else '실패 ' + str(failures)}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
