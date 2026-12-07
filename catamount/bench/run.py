# -*- coding: utf-8 -*-

"""跑基准：构建 → 遍历 → 重复操作 → 报分位数。

只报平均值是没用的：挂载层的延迟分布长尾很明显（第一次 lookup 要走
全路径、之后命中缓存）。所以这里固定报 p50/p90/p99 与最大值。
"""
from __future__ import annotations

import statistics
import time

from ..catalog.builder import build_catalog
from ..namespace.layout import build_paths
from ..testkit.server import FixtureServer
from ..vfs.mount import Mount
from .cases import EXTRA_FIXTURES, Suite


class BenchResult:
    def __init__(self, suite: str):
        self.suite = suite
        self.build_ms = 0.0
        self.lookup_ms: list[float] = []
        self.readdir_ms: list[float] = []
        self.read_ms: list[float] = []
        self.nodes = 0
        self.files = 0
        self.dirs = 0
        self.failures: list[str] = []

    def _pct(self, xs: list[float], q: float) -> float:
        if not xs:
            return 0.0
        ordered = sorted(xs)
        idx = min(len(ordered) - 1, int(round(q * (len(ordered) - 1))))
        return round(ordered[idx], 4)

    def as_dict(self) -> dict:
        def block(xs):
            if not xs:
                return {"n": 0}
            return {
                "n": len(xs),
                "p50": self._pct(xs, 0.50),
                "p90": self._pct(xs, 0.90),
                "p99": self._pct(xs, 0.99),
                "max": round(max(xs), 4),
                "mean": round(statistics.fmean(xs), 4),
            }

        return {
            "suite": self.suite,
            "build_ms": round(self.build_ms, 3),
            "nodes": self.nodes,
            "files": self.files,
            "dirs": self.dirs,
            "lookup": block(self.lookup_ms),
            "readdir": block(self.readdir_ms),
            "read": block(self.read_ms),
            "failures": self.failures,
        }


def _factory_for(suite: Suite):
    from ..data import fixtures

    def factory(spec):
        key = spec.get("fixture", "docs")
        if key in EXTRA_FIXTURES:
            return FixtureServer(EXTRA_FIXTURES[key]).handle
        return FixtureServer(fixtures.get(key)).handle

    return factory


def run_bench(suite: Suite, *, repeat: int | None = None) -> BenchResult:
    rep = int(repeat if repeat is not None else suite.repeat)
    res = BenchResult(suite.name)
    t0 = time.monotonic()
    cat = build_catalog(suite.servers, handler_factory=_factory_for(suite))
    ns = build_paths(cat, named_mount=suite.named)
    mount = Mount(cat, ns, config={"mount": {"named": suite.named}})
    res.build_ms = (time.monotonic() - t0) * 1000.0
    res.nodes = len(ns.by_node)
    res.files = len(ns.files)
    res.dirs = len(ns.dirs)

    file_paths = sorted(ns.files)
    dir_paths = sorted(ns.dirs) + [""]
    for _ in range(rep):
        for path in file_paths[:20]:
            started = time.monotonic()
            try:
                mount.getattr(path)
            except Exception as exc:  # noqa: BLE001
                res.failures.append(f"getattr {path}: {exc}")
            res.lookup_ms.append((time.monotonic() - started) * 1000.0)
        for path in dir_paths[:20]:
            started = time.monotonic()
            try:
                mount.readdir(path)
            except Exception as exc:  # noqa: BLE001
                res.failures.append(f"readdir {path}: {exc}")
            res.readdir_ms.append((time.monotonic() - started) * 1000.0)
        for path in file_paths[:10]:
            started = time.monotonic()
            try:
                mount.read_all(path)
            except Exception as exc:  # noqa: BLE001
                res.failures.append(f"read {path}: {exc}")
            res.read_ms.append((time.monotonic() - started) * 1000.0)
    return res


def run_all(suites: list[str] | None = None) -> list[BenchResult]:
    from .cases import suite_names

    names = suites or suite_names()
    out = []
    for name in names:
        from .cases import load_suite

        out.append(run_bench(load_suite(name)))
    return out


__all__ = ["BenchResult", "run_bench", "run_all"]
