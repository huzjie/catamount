# -*- coding: utf-8 -*-

"""测试公用：建挂载点、造 fixture、断言工具。"""
from __future__ import annotations

import copy

from catamount.catalog.builder import build_catalog
from catamount.data import fixtures
from catamount.exec.executor import Executor
from catamount.namespace.layout import build_paths
from catamount.testkit.server import FixtureServer
from catamount.vfs.mount import Mount


def factory(spec):
    return FixtureServer(fixtures.get(spec.get("fixture", "docs"))).handle


def mount_one(name: str = "docs", *, with_executor: bool = False) -> Mount:
    specs = [{"name": name, "transport": "memory", "fixture": name}]
    cat = build_catalog(specs, handler_factory=factory)
    mount = Mount(cat, build_paths(cat), config={"mount": {"named": False}})
    if with_executor:
        mount.executor = Executor(specs, handler_factory=factory)
    return mount


def mount_two(alpha: dict, beta: dict) -> Mount:
    """两个服务器，各自用传入的 fixture dict。"""
    def f(spec):
        return FixtureServer(alpha if spec["name"] == "alpha" else beta).handle

    specs = [
        {"name": "alpha", "transport": "memory", "fixture": "alpha"},
        {"name": "beta", "transport": "memory", "fixture": "beta"},
    ]
    cat = build_catalog(specs, handler_factory=f)
    return Mount(cat, build_paths(cat), config={"mount": {"named": False}})


def with_tool(server: dict, name: str, description: str = "") -> dict:
    """给一个 fixture 加一个工具，返回深拷贝。"""
    out = copy.deepcopy(server)
    out.setdefault("tools", []).append({
        "name": name,
        "description": description or f"{name} tool",
        "inputSchema": {"type": "object", "properties": {}},
    })
    out.setdefault("toolBehavior", {})[name] = {"kind": "text"}
    return out


def errno_name(exc: Exception) -> str:
    return getattr(exc, "name", "") or type(exc).__name__
