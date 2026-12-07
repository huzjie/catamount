# -*- coding: utf-8 -*-

"""节点与"不可访问"标记。

`Forbidden` 是一个**故意穿在异常上的返回对象**：当某个资源的字节拿不到
（权限/服务器不支持）时，我们不省略它——省略会让 `ls` 骗人；
也不抛错——抛错会让整个挂载失败。我们放一个占位节点，`open()` 时返回 EACCES。
"""
from __future__ import annotations

from dataclasses import dataclass, field


class NodeKind:
    TOOL = "tool"
    RESOURCE = "resource"
    SKILL = "skill"
    SKILL_FILE = "skill_file"
    TEMPLATE = "template"
    DIR = "dir"

    ALL = (TOOL, RESOURCE, SKILL, SKILL_FILE, TEMPLATE, DIR)


@dataclass
class Forbidden:
    """拿不到的字节：exists 为真，open 返回 EACCES。"""

    reason: str
    errno: int = 13

    def as_dict(self) -> dict:
        return {"forbidden": True, "reason": self.reason, "errno": self.errno}


@dataclass
class Node:
    id: str
    kind: str
    server: str
    name: str
    payload: dict = field(default_factory=dict)
    body: bytes | None = None
    size: int = 0
    mime: str = "text/plain"
    uri: str = ""
    mode: int = 0o444

    def is_tool(self) -> bool:
        return self.kind == NodeKind.TOOL

    def is_executable_bytes(self) -> str:
        return self.kind == NodeKind.TOOL

    def text(self) -> str:
        if self.body is None:
            return ""
        return self.body.decode("utf-8", "replace")

    def as_dict(self) -> dict:
        return {
            "id": self.id,
            "kind": self.kind,
            "server": self.server,
            "name": self.name,
            "size": self.size,
            "mime": self.mime,
            "uri": self.uri,
            "mode": oct(self.mode),
        }


def count_kinds(nodes) -> dict:
    out: dict[str, int] = {}
    for node in nodes:
        out[node.kind] = out.get(node.kind, 0) + 1
    return out


__all__ = ["Node", "NodeKind", "Forbidden", "count_kinds"]
