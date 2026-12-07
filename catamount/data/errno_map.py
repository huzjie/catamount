# -*- coding: utf-8 -*-

"""Linux errno → 语义说明 → 用户可执行动作。

VFS 层绝不能返回 EIO。EIO 的含义是"我也不知怎么了"，用户拿到之后
除了重启没有任何动作可做。这里每一行都要求给出一个能让人动手的下一步。
"""
from __future__ import annotations

ENOENT = 2
EACCES = 13
EBUSY = 16
EEXIST = 17
ENOTDIR = 20
EISDIR = 21
EINVAL = 22
ENOSPC = 28
EROFS = 30
ENOSYS = 38
ECONNRESET = 104
ETIMEDOUT = 110
EOPNOTSUPP = 95

TABLE = {
    ENOENT: ("No such file or directory", "catalog 里没有这个名字。Remount 后目录会刷新。"),
    EACCES: ("Permission denied", "该服务器声明的能力不含此项；检查 server.capabilities。"),
    EBUSY: ("Device or resource busy", "挂载点仍有打开的文件描述符，先关闭再 umount。"),
    EEXIST: ("File exists", "同名资源已存在；如需覆盖请用 --force-overlay 显式指定。"),
    ENOTDIR: ("Not a directory", "路径前缀是文件。用 ls -F 看尾部标记。"),
    EISDIR: ("Is a directory", "目标是目录，不能当作文件读。用 ls 或 search。"),
    EINVAL: ("Invalid argument", "参数类型与 declared schema 不符；--help 可看 schema。"),
    ENOSPC: ("No space left on device", "catalog 预算用尽，调大 catalog.max_bytes。"),
    EROFS: ("Read-only file system", "挂载点按设计只读；工具调用是唯一写路径。"),
    ENOSYS: ("Function not implemented", "该服务器没声明此能力（如没有 resources）。"),
    ECONNRESET: ("Connection reset by peer", "远端断开；provider 会自动重连一次。"),
    ETIMEDOUT: ("Connection timed out", "超过 server.timeout_ms；调大或换 endpoint。"),
    EOPNOTSUPP: ("Operation not supported", "此文件系统映射不提供该操作（如 truncate）。"),
}

DEFAULT = ("Input/output error", "未知错误；`catamount trace --last` 可看完整往返。")


def explain(no: int) -> tuple[str, str]:
    return TABLE.get(no, DEFAULT)


def message(no: int) -> str:
    return explain(no)[0]


def hint(no: int) -> str:
    return explain(no)[1]


def all_codes() -> list[int]:
    return sorted(TABLE)


__all__ = [
    "ENOENT", "EACCES", "EBUSY", "EEXIST", "ENOTDIR", "EISDIR", "EINVAL",
    "ENOSPC", "EROFS", "ENOSYS", "ECONNRESET", "ETIMEDOUT", "EOPNOTSUPP",
    "TABLE", "explain", "message", "hint", "all_codes",
]
