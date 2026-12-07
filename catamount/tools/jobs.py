# -*- coding: utf-8 -*-

"""后台作业：长工具调用不能饿死前台。

POSIX 里没有"异步 open"。所以这里用**作业表**：工具调用超时时，把请求挪进
后台线程，前台立刻返回 NEXT 空帧 + 一个 job id；下次任何调用进来时先把
已完成的作业结果取走。

关键约束（踩过的坑）：
- 后台线程绝不能直接碰 VFS 锁；结果只落在 JobTable 里，由前台取出。
- 作业表有上限（默认 32），满了拒绝新作业而不是排队——
  排队会让"慢"变成"卡住"，而卡住无法自愈。
"""
from __future__ import annotations

import threading
import time
import uuid


class Job:
    __slots__ = ("id", "name", "started", "finished", "result", "error", "thread")

    def __init__(self, job_id: str, name: str):
        self.id = job_id
        self.name = name
        self.started = time.monotonic()
        self.finished: float | None = None
        self.result: bytes | None = None
        self.error: str = ""
        self.thread: threading.Thread | None = None

    @property
    def done(self) -> bool:
        return self.result is not None or bool(self.error)

    def elapsed_ms(self) -> float:
        end = self.finished if self.finished is not None else time.monotonic()
        return (end - self.started) * 1000.0

    def as_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "done": self.done,
            "elapsed_ms": round(self.elapsed_ms(), 3),
            "error": self.error,
            "bytes": len(self.result or b""),
        }


class JobTable:
    def __init__(self, limit: int = 32):
        self.limit = limit
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()
        self.rejected = 0

    def spawn(self, name: str, fn, *args, **kwargs) -> Job | None:
        with self._lock:
            if len(self._jobs) >= self.limit:
                self.rejected += 1
                return None
            job = Job(uuid.uuid4().hex[:12], name)
            self._jobs[job.id] = job

        def run():
            try:
                job.result = fn(*args, **kwargs)
            except Exception as exc:  # noqa: BLE001 - 作业失败要落表，不能吞
                job.error = f"{type(exc).__name__}: {exc}"
            finally:
                job.finished = time.monotonic()

        thread = threading.Thread(target=run, name=f"job-{job.id}", daemon=True)
        job.thread = thread
        thread.start()
        return job

    def get(self, job_id: str) -> Job | None:
        return self._jobs.get(job_id)

    def take_done(self) -> list[Job]:
        """摘走所有已完成的作业（前台每轮调用前调用一次）。"""
        with self._lock:
            done = [j for j in self._jobs.values() if j.done]
            for job in done:
                self._jobs.pop(job.id, None)
            return done

    def reap(self, max_age_s: float = 600.0) -> int:
        cutoff = time.monotonic() - max_age_s
        with self._lock:
            dead = [j.id for j in self._jobs.values() if j.started < cutoff and not j.done]
            for job_id in dead:
                self._jobs.pop(job_id, None)
            return len(dead)

    def stats(self) -> dict:
        return {
            "active": len(self._jobs),
            "limit": self.limit,
            "rejected": self.rejected,
            "jobs": [j.as_dict() for j in self._jobs.values()],
        }


def background_stream(fn, *, poll_ms: float = 50.0, timeout_s: float = 120.0):
    """把 fn 的返回值按块流式产出的生成器（用于 SSE 控制面）。"""
    table = JobTable(limit=1)
    job = table.spawn("stream", fn)
    if job is None:
        yield b""
        return
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if job.done:
            if job.error:
                yield job.error.encode("utf-8")
            else:
                yield job.result or b""
            return
        time.sleep(poll_ms / 1000.0)
    yield b'{"error":"timeout"}'


__all__ = ["Job", "JobTable", "background_stream"]
