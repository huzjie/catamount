# -*- coding: utf-8 -*-

"""inode 与模式位。

MCP 世界里没有 inode。但我们申请 inode 号的方式决定了 **硬链接语义**：
`resources/skill/demo/SKILL.md` 与 `skills/demo/SKILL.md` 必须是同一个
inode（mcpfs 也是这么做的），否则 `find -samefile` 会给出两个结果、
`rsync` 会重复拷两遍。

所以 inode 表按 **节点 id** 分配，不按路径。
"""
from __future__ import annotations

import time


class Mode:
    DIR = 0o555
    FILE = 0o444
    EXEC = 0o555
    REG = 0o100000
    DIR_BIT = 0o040000


class Inode:
    __slots__ = ("ino", "kind", "mode", "size", "mtime", "atime", "nlink", "node_id",
                 "uid", "gid")

    def __init__(self, ino: int, kind: str, mode: int, size: int, node_id: str,
                 mtime: float | None = None, uid: int = 0, gid: int = 0):
        self.ino = ino
        self.kind = kind
        self.mode = mode
        self.size = size
        self.node_id = node_id
        self.mtime = time.time() if mtime is None else mtime
        self.atime = self.mtime
        self.nlink = 1
        self.uid = uid
        self.gid = gid

    @property
    def is_dir(self) -> bool:
        return self.kind == "dir"

    def st_mode(self) -> int:
        return (Mode.DIR_BIT if self.is_dir else Mode.REG) | self.mode

    def as_dict(self) -> dict:
        return {
            "ino": self.ino,
            "kind": self.kind,
            "mode": oct(self.st_mode()),
            "size": self.size,
            "mtime": round(self.mtime, 3),
            "nlink": self.nlink,
            "node_id": self.node_id,
        }

    def ls_line(self, name: str) -> str:
        """`ls -l` 风格的 10 列权限串 + 名字。"""
        if self.is_dir:
            perms = "d" + _rwx(self.mode)
        elif self.mode & 0o111:
            perms = "-" + _rwx(self.mode)
        else:
            perms = "-" + _rwx(self.mode)
        return f"{perms} {self.nlink:3d} {self.size:9d} {name}" + ("/" if self.is_dir else "")


def _rwx(mode: int) -> str:
    out = []
    for shift in (6, 3, 0):
        bits = (mode >> shift) & 0o7
        out.append("r" if bits & 4 else "-")
        out.append("w" if bits & 2 else "-")
        out.append("x" if bits & 1 else "-")
    return "".join(out)


class InodeTable:
    """按节点 id 分配 inode；同一节点多路径共享 inode（硬链接）。"""

    def __init__(self, start: int = 2):
        self._next = start
        self._by_node: dict[str, int] = {}
        self._by_ino: dict[int, Inode] = {}

    def alloc(self, node_id: str, kind: str, mode: int, size: int,
              mtime: float | None = None) -> Inode:
        existing = self._by_node.get(node_id)
        if existing is not None:
            inode = self._by_ino[existing]
            inode.nlink += 1
            return inode
        ino = self._next
        self._next += 1
        inode = Inode(ino, kind, mode, size, node_id, mtime=mtime)
        self._by_node[node_id] = ino
        self._by_ino[ino] = inode
        return inode

    def get(self, ino: int) -> Inode | None:
        return self._by_ino.get(ino)

    def by_node(self, node_id: str) -> Inode | None:
        ino = self._by_node.get(node_id)
        return self._by_ino.get(ino) if ino is not None else None

    def count(self) -> int:
        return len(self._by_ino)

    def hardlink_pairs(self) -> list[tuple[str, int]]:
        return [(nid, ino) for nid, ino in self._by_node.items()]

    def as_dict(self) -> dict:
        return {"inodes": len(self._by_ino), "next": self._next}


__all__ = ["Inode", "InodeTable", "Mode"]
