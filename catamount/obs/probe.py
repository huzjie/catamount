# -*- coding: utf-8 -*-

"""探测一台服务器：把原始返回原样摊出来。

`probe` 的存在理由：所有"挂不上"的问题，最终都要回到"服务器到底返回了什么"。
与其让用户去抓包，不如给一个命令直接打出来。
"""
from __future__ import annotations

import time

from ..mcp.client import Client
from ..mcp.transport import make_transport


def probe(config: dict, server: str | None = None) -> dict:
    specs = config.get("servers") or []
    if not specs:
        return {"name": "(none)", "warnings": ["配置里没有 servers"]}
    spec = specs[0]
    if server:
        match = [s for s in specs if s.get("name") == server]
        if match:
            spec = match[0]
    name = spec.get("name", "server")
    t0 = time.monotonic()
    transport = make_transport(spec, handler_factory=_factory)
    client = Client(transport, name=name)
    warnings: list[str] = []
    try:
        info = client.initialize()
        handshake_ms = (time.monotonic() - t0) * 1000.0
        t1 = time.monotonic()
        tools = client.list_tools()
        resources = client.list_resources()
        skills = client.list_skills()
        discovery_ms = (time.monotonic() - t1) * 1000.0
    finally:
        client.close()
    caps = sorted(k for k, v in (info.get("capabilities") or {}).items() if v is not None)
    for cap in ("prompts", "sampling", "elicitation"):
        if cap in caps:
            warnings.append(f"服务器声明了 {cap}，但挂载点没有对应映射（按设计忽略）")
    return {
        "name": name,
        "protocolVersion": info.get("protocolVersion", ""),
        "serverInfo": info.get("serverInfo", {}),
        "capabilities": caps,
        "tools": tools,
        "resources": resources,
        "skills": skills,
        "handshake_ms": round(handshake_ms, 3),
        "discovery_ms": round(discovery_ms, 3),
        "warnings": warnings,
    }


def _factory(spec):
    from ..data import fixtures
    from ..testkit.server import FixtureServer

    return FixtureServer(fixtures.get(spec.get("fixture", "docs"))).handle


__all__ = ["probe"]
