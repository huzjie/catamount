# -*- coding: utf-8 -*-

"""基准用例：每个用例对应一个**真实会遇到的形状**。

刻意分四类，因为它们的瓶颈完全不同：

    A. 小目录（1 服务器 3 工具）    → 固定开销主导
    B. 宽目录（200 个资源）         → 编码与排序主导
    C. 深路径（8 层嵌套）           → 单次 lookup 主导
    D. 碰撞（两服务器同名工具）     → 命名消解主导
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Suite:
    name: str
    servers: list[dict]
    named: bool = False
    repeat: int = 200
    expect: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {"name": self.name, "servers": [s["name"] for s in self.servers],
                "named": self.named, "repeat": self.repeat}


def _wide_fixture(count: int) -> dict:
    return {
        "name": "wide",
        "protocolVersion": "2026-11",
        "capabilities": {"resources": {}, "tools": {}},
        "serverInfo": {"name": "wide", "version": "1.0.0"},
        "resources": [
            {"uri": f"kb://doc/{i:04d}/page", "name": f"doc-{i:04d}",
             "mimeType": "text/plain", "text": f"page {i}"}
            for i in range(count)
        ],
        "tools": [],
    }


def _deep_fixture(depth: int) -> dict:
    uri = "deep://" + "/".join(f"l{i}" for i in range(depth)) + "/leaf"
    return {
        "name": "deep",
        "protocolVersion": "2026-11",
        "capabilities": {"resources": {}},
        "serverInfo": {"name": "deep", "version": "1.0.0"},
        "resources": [{"uri": uri, "name": "leaf", "mimeType": "text/plain", "text": "leaf"}],
    }


CASES = {
    "small": Suite(
        name="small",
        servers=[{"name": "docs", "transport": "memory", "fixture": "docs"}],
        repeat=500,
    ),
    "wide": Suite(
        name="wide",
        servers=[{"name": "wide", "transport": "memory", "fixture": "__wide_200"}],
        repeat=20,
    ),
    "deep": Suite(
        name="deep",
        servers=[{"name": "deep", "transport": "memory", "fixture": "__deep_8"}],
        repeat=500,
    ),
    "collide": Suite(
        name="collide",
        servers=[
            {"name": "docs", "transport": "memory", "fixture": "docs"},
            {"name": "local", "transport": "memory", "fixture": "local"},
        ],
        repeat=200,
    ),
}

EXTRA_FIXTURES = {
    "__wide_200": _wide_fixture(200),
    "__wide_1000": _wide_fixture(1000),
    "__deep_8": _deep_fixture(8),
    "__deep_16": _deep_fixture(16),
}


def load_suite(name: str) -> Suite:
    if name in CASES:
        return CASES[name]
    raise KeyError(f"unknown suite {name!r}; available: {', '.join(sorted(CASES))}")


def suite_names() -> list[str]:
    return sorted(CASES)


__all__ = ["Suite", "CASES", "EXTRA_FIXTURES", "load_suite", "suite_names"]
