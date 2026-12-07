# -*- coding: utf-8 -*-

"""MCP 扩展白名单与能力位。

mcpfs 只认 MCP Skills 扩展；任何未在白名单里的扩展都只读 ignore，
不会让挂载失败。这条策略保护的是"服务器加新东西不会炸老客户端"。
"""
from __future__ import annotations

KNOWN = {
    "skills": {
        "url": "https://skills.extensions.modelcontextprotocol.io/",
        "maps_to": "skills/",
        "notes": "跟随分页 manifest；open 时校验 SHA-256 与 size。",
    },
    "resources.directory": {
        "url": "https://modelcontextprotocol.io/specification/resources",
        "maps_to": "resources/directory/",
        "notes": "动态技能通过 resources/directory/read 枚举。",
    },
    "resource.subscribe": {
        "url": "https://modelcontextprotocol.io/specification/resources",
        "maps_to": "(watch)",
        "notes": "最多 8 个 URI 同时 watch；更新即 evict。",
    },
}

#: 能力位 → 该位为真时投影出来的顶层目录。
CAPABILITY_DIRS = {
    "resources": "resources",
    "skills": "skills",
    "tools": "tools",
}

#: 明确"没有文件系统映射"的能力，挂载时忽略并记一条 warning。
NO_FS_MAPPING = ("prompts", "sampling", "elicitation", "interactive_oauth")


def is_known(name: str) -> bool:
    return name in KNOWN


def maps_to(name: str) -> str:
    entry = KNOWN.get(name)
    return entry["maps_to"] if entry else ""


def unknown_among(names) -> list[str]:
    return [n for n in names if n not in KNOWN]


__all__ = ["KNOWN", "CAPABILITY_DIRS", "NO_FS_MAPPING", "is_known", "maps_to", "unknown_among"]
