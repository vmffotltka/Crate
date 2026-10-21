"""수집 작업 진행 상황 기록. 오래 걸리는 작업(일괄 수집 · 미리듣기 · 커버 확인)이 진행 상황을 파일로 남기면
화면(컬렉션 현황)이 읽어서 진행 막대 · 남은 시간 · 처리량을 보여준다.

data/cache/jobs/<이름>.json
  {name, label, status(running/done/failed), total, done, current, counts{...}, errors,
   started_at, updated_at, finished_at, eta_sec, rate_per_min}
"""
import json
import os
import time
from datetime import datetime, timezone

from crate.core.config import path


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def jobs_dir():
    return path("cache_dir") / "jobs"


class JobProgress:
    def __init__(self, name: str, label: str, total: int):
        self.path = jobs_dir() / f"{name}.json"
        self.t0 = time.time()
        self.state = {
            "name": name, "label": label, "status": "running", "total": total, "done": 0, "current": "",
            "counts": {}, "errors": 0, "started_at": _now(), "updated_at": _now(), "finished_at": None,
            "eta_sec": None, "rate_per_min": None, "pid": os.getpid(),
        }
        self._write()

    def tick(self, current: str, error: bool = False, **counts: int) -> None:
        s = self.state
        s["done"] += 1
        s["current"] = current
        s["errors"] += int(error)
        for k, v in counts.items():
            s["counts"][k] = s["counts"].get(k, 0) + v
        elapsed = max(1e-6, time.time() - self.t0)
        rate = s["done"] / elapsed
        s["rate_per_min"] = round(rate * 60, 1)
        s["eta_sec"] = round((s["total"] - s["done"]) / rate) if rate else None
        s["updated_at"] = _now()
        self._write()

    def finish(self, failed: bool = False) -> None:
        self.state.update(status="failed" if failed else "done", finished_at=_now(), updated_at=_now(), eta_sec=0)
        self._write()

    def _write(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.state, ensure_ascii=False), encoding="utf-8")
        # Windows: 대시보드가 읽는 순간에는 바꿔치기가 거부된다. 진행 기록은 다음 갱신 때 다시 쓰이므로
        # 잠깐 재시도한 뒤에도 안 되면 이번 기록만 건너뛴다(수집 작업 자체를 멈추지 않는다).
        for _ in range(20):
            try:
                tmp.replace(self.path)
                return
            except PermissionError:
                time.sleep(0.05)


def read_jobs() -> list[dict]:
    """기록된 작업들. 'running' 인데 10분 넘게 갱신이 없으면 중단된 것으로 본다."""
    out = []
    d = jobs_dir()
    if not d.exists():
        return out
    for p in sorted(d.glob("*.json")):
        try:
            job = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if job.get("status") == "running":
            updated = datetime.fromisoformat(job["updated_at"])
            if (datetime.now(timezone.utc) - updated).total_seconds() > 600:
                job["status"] = "stalled"
        out.append(job)
    return out
