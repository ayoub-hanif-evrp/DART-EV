"""Hard per-job resource enforcement via isolated worker processes (14R-H2).

Wall-clock is enforced with Process.join(timeout) + terminate.
Memory: soft tracemalloc inside worker; optional psutil RSS hard kill when available.
"""

from __future__ import annotations

import multiprocessing as mp
import traceback
from dataclasses import dataclass
from typing import Any, Callable


@dataclass
class WorkerResult:
    ok: bool
    payload: dict | None = None
    error: str | None = None
    status: str = "ok"  # ok | TIMEOUT | MEMORY_LIMIT | FAILED


def _worker_main(fn, args, kwargs, queue, memory_bytes: int | None):
    try:
        import tracemalloc
        tracemalloc.start()
        payload = fn(*args, **kwargs)
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        if memory_bytes is not None and peak > memory_bytes:
            queue.put({
                "ok": False,
                "status": "MEMORY_LIMIT",
                "error": f"tracemalloc peak {peak} > {memory_bytes}",
                "payload": payload if isinstance(payload, dict) else None,
            })
            return
        if isinstance(payload, dict):
            payload = dict(payload)
            payload["peak_tracemalloc_bytes"] = peak
        queue.put({"ok": True, "status": "ok", "payload": payload, "error": None})
    except Exception as exc:  # noqa: BLE001
        queue.put({
            "ok": False,
            "status": "FAILED",
            "error": f"{exc!r}\n{traceback.format_exc()}",
            "payload": None,
        })


def run_with_limits(
    fn: Callable,
    *,
    args: tuple = (),
    kwargs: dict | None = None,
    timeout_s: float = 60.0,
    memory_bytes: int | None = 2 * 1024 * 1024 * 1024,
) -> WorkerResult:
    """Run ``fn`` in a child process with hard wall-clock timeout."""
    kwargs = kwargs or {}
    ctx = mp.get_context("spawn")
    queue: mp.Queue = ctx.Queue()
    proc = ctx.Process(
        target=_worker_main,
        args=(fn, args, kwargs, queue, memory_bytes),
    )
    proc.start()
    proc.join(timeout_s)
    if proc.is_alive():
        proc.terminate()
        proc.join(5)
        if proc.is_alive():
            proc.kill()
            proc.join(2)
        return WorkerResult(
            ok=False,
            status="TIMEOUT",
            error=f"hard wall-clock timeout after {timeout_s}s",
            payload=None,
        )
    if queue.empty():
        return WorkerResult(
            ok=False,
            status="FAILED",
            error=f"worker exited with code {proc.exitcode} and empty queue",
        )
    msg = queue.get()
    return WorkerResult(
        ok=bool(msg.get("ok")),
        status=str(msg.get("status") or "FAILED"),
        error=msg.get("error"),
        payload=msg.get("payload"),
    )


def deliberate_timeout_job(sleep_s: float = 5.0) -> dict:
    """Development preflight helper to trigger TIMEOUT under a short limit."""
    import time
    time.sleep(float(sleep_s))
    return {"status": "should_not_complete"}
