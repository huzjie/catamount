# -*- coding: utf-8 -*-

"""内部错误 → POSIX errno。

唯一的纪律：**永远不要返回 EIO**。
EIO 等于说"我也不知道怎么了"，用户除了重启没有动作可做。
这里的每条映射都必须指向一个能让人动手的下一步（见 data/errno_map.hint）。
"""
from __future__ import annotations

from ..data import errno_map


class OsError(Exception):
    """带 errno 与 hint 的错误。CLI 会打 `ENOENT: <msg>` 和缩进一行的 hint。"""

    def __init__(self, no: int, message: str = "", *, hint: str = "", path: str = ""):
        self.errno = no
        self.path = path
        fallback_msg, fallback_hint = errno_map.explain(no)
        self.message = message or fallback_msg
        self.hint = hint or fallback_hint
        super().__init__(self.message)

    @property
    def name(self) -> str:
        names = {v: k for k, v in vars(errno_map).items() if k.startswith("E") and isinstance(v, int)}
        return names.get(self.errno, f"E{self.errno}")

    def as_dict(self) -> dict:
        return {"errno": self.errno, "name": self.name, "message": self.message,
                "hint": self.hint, "path": self.path}

    def __str__(self) -> str:
        prefix = f"{self.path}: " if self.path else ""
        return f"{prefix}{self.name}: {self.message}"


def to_errno(exc: BaseException) -> int:
    """把任意异常归一成 errno。归一表是**穷举**的，不做"猜"。"""
    from ..errors import (
        AbiError,
        BudgetError,
        CatalogOverflow,
        ConfigError,
        NamespaceError,
        ProtocolError,
        ToolError,
        TransportError,
    )

    if isinstance(exc, OsError):
        return exc.errno
    if isinstance(exc, (BudgetError, CatalogOverflow)):
        return errno_map.ENOSPC
    if isinstance(exc, TransportError):
        return errno_map.ETIMEDOUT
    if isinstance(exc, ProtocolError):
        return errno_map.EPROTO if hasattr(errno_map, "EPROTO") else errno_map.EINVAL
    if isinstance(exc, ToolError):
        return errno_map.EINVAL
    if isinstance(exc, NamespaceError):
        return errno_map.ENOENT
    if isinstance(exc, ConfigError):
        return errno_map.EINVAL
    if isinstance(exc, AbiError):
        return errno_map.EINVAL
    if isinstance(exc, PermissionError):
        return errno_map.EACCES
    if isinstance(exc, FileNotFoundError):
        return errno_map.ENOENT
    if isinstance(exc, IsADirectoryError):
        return errno_map.EISDIR
    if isinstance(exc, NotADirectoryError):
        return errno_map.ENOTDIR
    if isinstance(exc, TimeoutError):
        return errno_map.ETIMEDOUT
    if isinstance(exc, ConnectionResetError):
        return errno_map.ECONNRESET
    if isinstance(exc, NotImplementedError):
        return errno_map.ENOSYS
    # 兜底不是 EIO，而是 EINVAL —— 至少它意味着"参数有问题，改一下试试"。
    return errno_map.EINVAL


def errno_for(condition: str) -> int:
    table = {
        "missing": errno_map.ENOENT,
        "denied": errno_map.EACCES,
        "is_dir": errno_map.EISDIR,
        "not_dir": errno_map.ENOTDIR,
        "readonly": errno_map.EROFS,
        "busy": errno_map.EBUSY,
        "overflow": errno_map.ENOSPC,
        "timeout": errno_map.ETIMEDOUT,
        "unsupported": errno_map.EOPNOTSUPP,
    }
    return table.get(condition, errno_map.EINVAL)


def raise_for(condition: str, message: str = "", *, path: str = "") -> None:
    raise OsError(errno_for(condition), message, path=path)


def readonly(path: str, operation: str) -> None:
    raise OsError(
        errno_map.EROFS,
        f"cannot {operation} on a read-only mount",
        hint="挂载点按设计只读；要改远端请执行 tools/ 下的脚本",
        path=path,
    )


__all__ = ["OsError", "to_errno", "errno_for", "raise_for", "readonly"]
