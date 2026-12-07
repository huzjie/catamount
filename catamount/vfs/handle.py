# -*- coding: utf-8 -*-

"""文件句柄：open 之后的一致性保证。

一条硬要求：**打开的文件读到的字节是固定快照**。
所以 `open()` 时把 body 拷进 handle；后续 seek/read 全在 handle 上做，
不再碰服务器、也不再看缓存。缓存过期只影响"下一次 open"。

这条规则换来的是：`dd`、`rsync`、`grep` 这些工具的读取是稳定的，
不会读到一半换了版本——这是"部分读"最容易被忽略的正确性来源。
"""
from __future__ import annotations

from ..data import errno_map
from .oserror_map import OsError


class FileHandle:
    __slots__ = ("fd", "inode", "body", "offset", "path", "opened_at", "reads")

    def __init__(self, fd: int, inode, body: bytes, path: str):
        self.fd = fd
        self.inode = inode
        self.body = body
        self.offset = 0
        self.path = path
        self.opened_at = 0.0
        self.reads = 0

    def read(self, count: int = -1) -> bytes:
        if count is None or count < 0:
            end = len(self.body)
        else:
            end = min(len(self.body), self.offset + count)
        chunk = self.body[self.offset:end]
        self.offset = end
        self.reads += 1
        return chunk

    def seek(self, offset: int, whence: int = 0) -> int:
        if whence == 0:
            new = offset
        elif whence == 1:
            new = self.offset + offset
        elif whence == 2:
            new = len(self.body) + offset
        else:
            raise OsError(errno_map.EINVAL, "bad whence")
        if new < 0:
            raise OsError(errno_map.EINVAL, "negative seek")
        self.offset = new
        return self.offset

    def eof(self) -> bool:
        return self.offset >= len(self.body)

    def remaining(self) -> int:
        return max(0, len(self.body) - self.offset)

    def snapshot(self) -> dict:
        return {
            "path": self.path,
            "ino": self.inode.ino,
            "size": len(self.body),
            "offset": self.offset,
            "reads": self.reads,
        }


class HandleTable:
    def __init__(self, limit: int = 1024):
        self.limit = limit
        self._handles: dict[int, FileHandle] = {}
        self._next = 3
        self.closed = 0

    def open(self, inode, body: bytes, path: str) -> FileHandle:
        if len(self._handles) >= self.limit:
            raise OsError(errno_map.ENOSPC, f"too many open files ({self.limit})")
        fd = self._next
        self._next += 1
        handle = FileHandle(fd, inode, body, path)
        self._handles[fd] = handle
        inode.nlink = max(inode.nlink, 1)
        return handle

    def get(self, fd: int) -> FileHandle:
        handle = self._handles.get(fd)
        if handle is None:
            raise OsError(errno_map.EINVAL, f"bad file descriptor {fd}")
        return handle

    def close(self, fd: int) -> None:
        if self._handles.pop(fd, None) is not None:
            self.closed += 1

    def all(self) -> list[FileHandle]:
        return list(self._handles.values())

    def drain(self) -> int:
        n = len(self._handles)
        self._handles.clear()
        self.closed += n
        return n

    def as_dict(self) -> dict:
        return {"open": len(self._handles), "limit": self.limit, "closed": self.closed}


__all__ = ["FileHandle", "HandleTable"]
