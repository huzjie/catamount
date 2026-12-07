# -*- coding: utf-8 -*-

"""顶层 `search` 脚本的语义。

`/mnt/mcp/search 'streaming'` 在一个真正的文件系统里应该跟
`grep -r` 差不多，但它**不发 MCP 请求**——因为 catalog 已经全在内存里，
检索是纯本地操作。这是 mcpfs 明确写出来的行为，也是"挂载"相对
"每次调 API"最大的优势之一。
"""
from __future__ import annotations

import json

SHEBANG = "#!/bin/bash"

TEMPLATE = r"""#!/bin/bash
# catamount catalog search - local only, no MCP request
# usage: search [--tools] [--resources] [--skills] [-i] <needle>
set -u
: "${CATAMOUNT_HELPER:=@HELPER@}"
exec "$CATAMOUNT_HELPER" search "$@"
"""


def compile_search_script() -> str:
    return TEMPLATE


def match(path: str, node: dict, needle: str, *, case_sensitive: bool = False) -> bool:
    """匹配要打在"名字 + 声明的描述"上，不是打在字节上。

    为什么不是字节？因为字节可能很大（一个 JSON 资源 3 MB），
    而 grep 的语义要求"能扫到名字"。mcpfs 的 search 也只扫 catalog 快照。

    为什么不用正则？因为用户输入会带 `(`、`[` 这类字符，
    一个正则实现必然在小数点上翻车。子串匹配 + 大小写开关就够。
    """
    hay = path
    ref = node.get("ref")
    if ref is not None:
        for attr in ("name", "description", "uri", "mime"):
            value = getattr(ref, attr, None)
            if isinstance(value, str) and value:
                hay += " " + value
        if isinstance(ref, dict):
            for key in ("name", "description", "uri", "mimeType"):
                value = ref.get(key)
                if isinstance(value, str):
                    hay += " " + value
    if not case_sensitive:
        hay = hay.lower()
        needle = needle.lower()
    return needle in hay


def scope_of(path: str) -> str:
    top = path.split("/")[0]
    return top if top in ("tools", "resources", "skills") else "other"


def filter_scope(paths: list[str], scope: tuple[str, ...]) -> list[str]:
    if not scope:
        return paths
    return [p for p in paths if scope_of(p) in scope]


def describe(path: str, node: dict) -> str:
    ref = node.get("ref")
    if hasattr(ref, "name"):
        return f"{path}\t{getattr(ref, 'name', '')}"
    if isinstance(ref, dict):
        return f"{path}\t{ref.get('name', '')}"
    return path


__all__ = ["compile_search_script", "match", "scope_of", "filter_scope", "describe"]
