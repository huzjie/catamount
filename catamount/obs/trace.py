# -*- coding: utf-8 -*-

"""环形 trace：只保留最近 N 条，但每条都要完整。

为什么不落盘？因为挂载层的诊断发生在"刚刚出错"那一刻，
写磁盘反而引入新的失败面。需要长期留存时用 `catamount stats`。
"""
from __future__ import annotations

import time


class TraceRing:
    def __init__(self, limit: int = 512):
        self.limit = limit
        self._items: list[dict] = []

    def add(self, kind: str, **fields) -> None:
        item = {"ts": round(time.time(), 3), "kind": kind}
        item.update(fields)
        self._items.append(item)
        if len(self._items) > self.limit:
            del self._items[: self.limit // 2]

    def last(self, n: int = 20) -> list[dict]:
        return self._items[-n:]

    def by_kind(self, kind: str) -> list[dict]:
        return [i for i in self._items if i["kind"] == kind]

    def stats(self) -> dict:
        kinds: dict[str, int] = {}
        for item in self._items:
            kinds[item["kind"]] = kinds.get(item["kind"], 0) + 1
        return {"size": len(self._items), "limit": self.limit, "kinds": kinds}

    def clear(self) -> None:
        self._items.clear()


__all__ = ["TraceRing"]
