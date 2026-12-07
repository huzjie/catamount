# -*- coding: utf-8 -*-

"""缓存失效策略。

挂载期间**不变的东西**：名字（路径）。挂载期间**会变的东西**：资源字节。

所以这里只管字节：每条缓存带 `expires_at`；服务器的 `ttlMs` 更短则用它；
工具调用结束后清掉该服务器的全部资源/技能缓存（因为工具可能改了远端）；
订阅通知到达时只 evict 那一个 URI。
"""
from __future__ import annotations

import time

from ..data import constants


class Entry:
    __slots__ = ("key", "body", "mime", "stored_at", "ttl_ms", "digest", "hits")

    def __init__(self, key: str, body: bytes, mime: str, ttl_ms: int):
        self.key = key
        self.body = body
        self.mime = mime
        self.stored_at = time.monotonic()
        self.ttl_ms = ttl_ms
        self.digest = hash(body)
        self.hits = 0

    def expired(self, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        return (now - self.stored_at) * 1000.0 > self.ttl_ms

    @property
    def size(self) -> int:
        return len(self.body)


class Cache:
    """容量 256 条 / 16 MiB 的 LRU。超了按最久未用逐出。"""

    def __init__(self, max_entries: int = constants.CACHE_MAX_ENTRIES,
                 max_bytes: int = constants.CACHE_MAX_BYTES):
        self.max_entries = max_entries
        self.max_bytes = max_bytes
        self._data: dict[str, Entry] = {}
        self._bytes = 0
        self.evictions = 0
        self.stale_reads = 0

    def get(self, key: str) -> Entry | None:
        entry = self._data.get(key)
        if entry is None:
            return None
        if entry.expired():
            self.evict(key)
            self.stale_reads += 1
            return None
        entry.hits += 1
        # 触碰顺序：重新插入让它变成"最近使用"
        self._data.pop(key, None)
        self._data[key] = entry
        return entry

    def put(self, key: str, body: bytes, mime: str = "text/plain",
            ttl_ms: int = constants.DEFAULT_TTL_MS) -> Entry:
        if key in self._data:
            self._bytes -= self._data[key].size
        entry = Entry(key, body, mime, ttl_ms)
        self._data[key] = entry
        self._bytes += entry.size
        self._trim()
        return entry

    def update_if_changed(self, key: str, body: bytes) -> bool:
        """只有字节真的变了才刷 mtime；相同字节保留原时间戳。"""
        entry = self._data.get(key)
        if entry is None:
            return True
        if entry.body == body:
            entry.hits += 1
            return False
        self.evict(key)
        return True

    def evict(self, key: str) -> bool:
        entry = self._data.pop(key, None)
        if entry is None:
            return False
        self._bytes -= entry.size
        self.evictions += 1
        return True

    def clear_server(self, server: str) -> int:
        keys = [k for k in self._data if k.startswith(server + "::")]
        for k in keys:
            self.evict(k)
        return len(keys)

    def clear(self) -> None:
        self.evictions += len(self._data)
        self._data.clear()
        self._bytes = 0

    def _trim(self) -> None:
        while len(self._data) > self.max_entries or self._bytes > self.max_bytes:
            oldest = next(iter(self._data), None)
            if oldest is None:
                break
            self.evict(oldest)

    def stats(self) -> dict:
        return {
            "entries": len(self._data),
            "bytes": self._bytes,
            "max_entries": self.max_entries,
            "max_bytes": self.max_bytes,
            "utilization": round(self._bytes / max(1, self.max_bytes), 4),
            "evictions": self.evictions,
            "stale_reads": self.stale_reads,
            "hits": sum(e.hits for e in self._data.values()),
        }


class Subscription:
    """最多 8 个 URI 的 watch 表。"""

    def __init__(self, limit: int = constants.MAX_SUBSCRIPTIONS):
        self.limit = limit
        self.uris: list[str] = []
        self.dropped: list[str] = []

    def add(self, uri: str) -> bool:
        if uri in self.uris:
            return True
        if len(self.uris) >= self.limit:
            self.dropped.append(self.uris.pop(0))
        self.uris.append(uri)
        return True

    def remove(self, uri: str) -> bool:
        if uri in self.uris:
            self.uris.remove(uri)
            return True
        return False

    def as_dict(self) -> dict:
        return {"watching": list(self.uris), "dropped": list(self.dropped), "limit": self.limit}


__all__ = ["Cache", "Entry", "Subscription"]
