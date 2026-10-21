"""외부 API 호출용 HTTP 세션.

NF2006(외부 API 예절): 재시도, 최소 호출 간격, 연락처가 들어간 User-Agent 를 한곳에서 지킨다.
수집 단계(메타데이터, 위키 문서)는 모두 이 세션을 통해 외부를 호출한다.
"""
import os
import sys
import threading
import time

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from crate.core import config  # noqa: F401  .env(WIKI_CONTACT)를 어떤 경로로 불려도 먼저 읽게 한다

APP_NAME = "HipHopLab/0.1"
_warned = False


def user_agent() -> str:
    global _warned
    contact = os.getenv("WIKI_CONTACT", "").strip()
    if not contact:
        if not _warned:
            print("[warn] WIKI_CONTACT 가 비어 있습니다. .env 에 연락처를 넣어 주세요 (NF2006).", file=sys.stderr)
            _warned = True
        return f"{APP_NAME} (SSAFY AI core project; educational use) python-requests/{requests.__version__}"
    return f"{APP_NAME} ({contact}) python-requests/{requests.__version__}"


class PoliteSession:
    """호출 간격과 재시도를 강제하는 requests 세션 래퍼."""

    def __init__(self, min_interval: float = 0.5, timeout: float = 60.0):
        retry = Retry(
            total=5,
            backoff_factor=1.5,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=("GET", "POST"),
            respect_retry_after_header=True,
        )
        self.session = requests.Session()
        self.session.mount("https://", HTTPAdapter(max_retries=retry))
        self.session.headers["User-Agent"] = user_agent()
        self.min_interval = min_interval
        self.timeout = timeout
        self._next_slot = 0.0
        self._lock = threading.Lock()

    def _throttle(self) -> None:
        """여러 스레드가 함께 써도 요청 '시작' 간격이 min_interval 이상이 되도록 차례(슬롯)를 예약한다.
        응답을 기다리는 동안 다음 요청이 출발할 수 있어, 간격은 지키면서 전체 대기 시간은 줄어든다."""
        with self._lock:
            now = time.monotonic()
            slot = max(now, self._next_slot)
            self._next_slot = slot + self.min_interval
        if slot > now:
            time.sleep(slot - now)

    def request_json(self, method: str, url: str, **kwargs) -> dict:
        self._throttle()
        resp = self.session.request(method, url, timeout=self.timeout, **kwargs)
        resp.raise_for_status()
        return resp.json()

    def get_json(self, url: str, params: dict | None = None, **kwargs) -> dict:
        return self.request_json("GET", url, params=params, **kwargs)

    def post_json(self, url: str, data: dict | None = None, **kwargs) -> dict:
        return self.request_json("POST", url, data=data, **kwargs)
