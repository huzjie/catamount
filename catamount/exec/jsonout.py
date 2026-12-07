# -*- coding: utf-8 -*-

"""输出的三种形态与它们的稳定序列化。

mcpfs 的三条规则，本项目逐条实现并加了测试：

1. `structuredContent` 存在就打印它（**包括显式的 null**，不能被 `or` 吞掉）；
2. 否则打印 `content` 数组；
3. 数组里只有一个无 annotations 的 text 块时，**裸打文本**。

第 3 条是最容易漏的：漏了它，`curl | jq` 的体验会变成"多一层引号"。
第 1 条的 `null` 是最容易写成 bug 的：`if result.get("structuredContent")`
会把 `null` 判成"不存在"。
"""
from __future__ import annotations

import json

MISSING = object()


def pick_payload(result: dict) -> tuple[str, object]:
    """返回 (形态标签, 值)。标签 ∈ {structured, content_verbatim, content_json}。"""
    if "structuredContent" in result:
        return "structured", result["structuredContent"]
    content = result.get("content")
    if content is None:
        return "content_json", None
    if not isinstance(content, list):
        return "content_json", content
    if len(content) == 1:
        item = content[0]
        if isinstance(item, dict) and item.get("type") == "text" and not item.get("annotations"):
            return "content_verbatim", item.get("text", "")
    return "content_json", content


def render(result: dict, *, pretty: bool = False) -> bytes:
    form, value = pick_payload(result)
    if form == "content_verbatim":
        return str(value).encode("utf-8")
    return dumps(value, pretty=pretty)


def dumps(value, *, pretty: bool = False) -> bytes:
    if pretty:
        text = json.dumps(value, ensure_ascii=False, indent=2)
    else:
        text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return (text + "\n").encode("utf-8")


def ensure_trailing_newline(blob: bytes) -> bytes:
    if blob.endswith(b"\n"):
        return blob
    return blob + b"\n"


def shape_of(result: dict) -> str:
    """诊断用：把结果形状压成一个短标签，便于在日志里对比。"""
    if result.get("isError"):
        return "error"
    if "structuredContent" in result:
        return "structured"
    content = result.get("content") or []
    if len(content) == 1 and content[0].get("type") == "text":
        return "text"
    kinds = ",".join(sorted({c.get("type", "?") for c in content})) or "empty"
    return f"content:{kinds}"


__all__ = ["pick_payload", "render", "dumps", "ensure_trailing_newline", "shape_of", "MISSING"]
