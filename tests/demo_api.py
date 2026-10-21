"""화면 확인용 데모 API 서버: 가짜 LLM · 임베딩(tests.demo_server 와 동일)으로 FastAPI + 웹 프론트를 띄운다.

실행: python -m tests.demo_api [포트]   →  http://localhost:8600
"""
import sys

import tests.demo_server  # noqa: F401  가짜 LLM · 임베딩 · 테스트용 Chroma 설정을 먼저 적용

if __name__ == "__main__":
    import uvicorn

    from crate.api.server import app

    uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[1]) if len(sys.argv) > 1 else 8600, log_level="warning")
