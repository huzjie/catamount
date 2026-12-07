# -*- coding: utf-8 -*-

"""一次性打开挂载点并自动清理的上下文管理器。

CLI 里大多数子命令都是"打开 → 做一件事 → 关掉"。把这段重复逻辑收在这里，
好处是 **Executor 的 client 一定会被关闭**——否则 serve 模式会泄漏 HTTP 连接。
"""
from __future__ import annotations

from contextlib import contextmanager

from .catalog.builder import build_catalog
from .config import load
from .exec.executor import Executor
from .namespace.layout import build_paths
from .vfs.mount import Mount


def _handler_factory(spec):
    from .data import fixtures
    from .testkit.server import FixtureServer

    return FixtureServer(fixtures.get(spec.get("fixture", "docs"))).handle


@contextmanager
def open_mount(config_path: str = "config.yaml", *, config: dict | None = None):
    cfg = config or load(config_path)
    cat = build_catalog(cfg["servers"], handler_factory=_handler_factory)
    ns = build_paths(cat, named_mount=bool(cfg["mount"]["named"]))
    executor = Executor(cfg["servers"], handler_factory=_handler_factory)
    mount = Mount(cat, ns, config=cfg, executor=executor)
    try:
        yield mount
    finally:
        executor.close()


__all__ = ["open_mount"]
