# -*- coding: utf-8 -*-

"""分页收敛：把 nextCursor 循环拉平成"全量或失败"。

为什么不在挂载点里保留游标？
因为 POSIX `ls` 不接受"下一页稍后到"。半截 catalog 会让人误以为
"这个服务器就这些资源"，而实际上只是没拉完。
"""
from __future__ import annotations

from ..errors import ProtocolError

MAX_PAGES = 100


def drain(fetch_page, *, max_pages: int = MAX_PAGES) -> list:
    """反复调用 fetch_page(cursor) 直到 nextCursor 为空。

    fetch_page 必须返回 (items, next_cursor)。
    """
    out: list = []
    cursor = None
    for _ in range(max_pages):
        items, cursor = fetch_page(cursor)
        if items:
            out.extend(items)
        if not cursor:
            return out
    raise ProtocolError(
        f"pagination did not terminate in {max_pages} pages",
        hint="服务器 nextCursor 可能没推进；用 probe 看原始分页返回值",
    )


def merge_pages(pages: list[list]) -> list:
    """把已分好页的多页合并，保持原顺序（稳定，不排序）。"""
    out: list = []
    for page in pages:
        out.extend(page)
    return out


def page_stats(pages: list[list]) -> dict:
    sizes = [len(p) for p in pages]
    return {"pages": len(sizes), "items": sum(sizes), "max_page": max(sizes) if sizes else 0}


__all__ = ["drain", "merge_pages", "page_stats", "MAX_PAGES"]
