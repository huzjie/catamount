# -*- coding: utf-8 -*-

"""把 catalog/refresh.Cache 适配成 vfs 层能用的接口。

为什么要中间夹一层？因为 vfs 层不该知道 MCP 的存在。它只需要问
"这个 key 的字节是多少、过期没有"，取不到就让上层去服务器拉。
"""
from __future__ import annotations

from ..catalog.refresh import Cache


class CacheBridge:
    def __init__(self, cache: Cache | None = None):
        self.cache = cache or Cache()
        self.misses = 0
        self.hits = 0

    def get(self, key: str) -> bytes | None:
        entry = self.cache.get(key)
        if entry is None:
            self.misses += 1
            return None
        self.hits += 1
        return entry.body

    def put(self, key: str, body: bytes, *, mime: str = "text/plain", ttl_ms: int = 30_000) -> None:
        self.cache.put(key, body, mime=mime, ttl_ms=ttl_ms)

    def invalidate_server(self, server: str) -> int:
        return self.cache.clear_server(server)

    def stats(self) -> dict:
        out = self.cache.stats()
        out["hits_bridge"] = self.hits
        out["misses"] = self.misses
        total = self.hits + self.misses
        out["hit_ratio"] = round(self.hits / total, 4) if total else 0.0
        return out


__all__ = ["CacheBridge"]
