# -*- coding: utf-8 -*-

"""调用计数：每个 VFS 操作都要能报出次数与耗时。

没有这个，调优只能靠感觉。`catamount stats` 直接打这张表。
"""
from __future__ import annotations

import time

OPS = ("lookup", "getattr", "readdir", "open", "read", "readlink", "search", "exec")


class StatsCounter:
    def __init__(self):
        self.counts = {op: 0 for op in OPS}
        self.time_ms = {op: 0.0 for op in OPS}
        self.errors: dict[str, int] = {}
        self.started = time.monotonic()

    def tick(self, op: str, elapsed_ms: float = 0.0) -> None:
        self.counts[op] = self.counts.get(op, 0) + 1
        self.time_ms[op] = self.time_ms.get(op, 0.0) + elapsed_ms

    def error(self, code: str) -> None:
        self.errors[code] = self.errors.get(code, 0) + 1

    def wrap(self, op: str):
        """返回一个上下文管理器，自动计时。"""
        return _Timer(self, op)

    def total(self) -> int:
        return sum(self.counts.values())

    def uptime_s(self) -> float:
        return time.monotonic() - self.started

    def as_dict(self) -> dict:
        return {
            "counts": dict(self.counts),
            "avg_ms": {op: round(ms / max(1, self.counts.get(op, 0)), 4)
                       for op, ms in self.time_ms.items()},
            "errors": dict(sorted(self.errors.items())),
            "total": self.total(),
            "uptime_s": round(self.uptime_s(), 3),
        }

    def reset(self) -> None:
        self.counts = {op: 0 for op in OPS}
        self.time_ms = {op: 0.0 for op in OPS}
        self.errors = {}
        self.started = time.monotonic()


class _Timer:
    def __init__(self, counter: StatsCounter, op: str):
        self.counter = counter
        self.op = op
        self.t0 = 0.0

    def __enter__(self):
        self.t0 = time.monotonic()
        return self

    def __exit__(self, exc_type, exc, tb):
        elapsed = (time.monotonic() - self.t0) * 1000.0
        self.counter.tick(self.op, elapsed)
        if exc_type is not None:
            from .oserror_map import to_errno

            self.counter.error(f"E{to_errno(exc)}")
        return False


__all__ = ["StatsCounter", "OPS"]
