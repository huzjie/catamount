# -*- coding: utf-8 -*-

"""异常层级。

设计原则：每一个能被用户看见的错误都必须能回答两个问题——
1. 这是谁的问题（调用方 / 服务器 / 挂载点）？
2. 用户下一步能做什么？

所以 Errno 都带 `hint` 字段，CLI 会把它打在错误行下一行缩进输出。
裸 raise RuntimeError("failed") 在本项目里是禁止的。
"""
from __future__ import annotations


class CatamountError(Exception):
    """所有自有异常的基类。"""

    code = "E_CATAMOUNT"
    hint = ""

    def __init__(self, message: str, *, hint: str = "", code: str | None = None):
        super().__init__(message)
        self.message = message
        if hint:
            self.hint = hint
        if code:
            self.code = code

    def as_dict(self) -> dict:
        return {"code": self.code, "message": self.message, "hint": self.hint}

    def __str__(self) -> str:
        return f"{self.code}: {self.message}"


class ConfigError(CatamountError):
    code = "E_CONFIG"
    hint = "检查 YAML 缩进与字段名；`catamount doctor` 会列出全部已知字段。"


class ProtocolError(CatamountError):
    code = "E_PROTOCOL"
    hint = "先跑 `catamount probe --server <name>` 看服务器握手返回的真实报文。"


class TransportError(CatamountError):
    code = "E_TRANSPORT"
    hint = "检查 endpoint 可达性；stdio 服务器要让 --command 的执行路径存在。"


class NamespaceError(CatamountError):
    code = "E_NAMESPACE"
    hint = "运行 `catamount mount --dry-run` 可以看到投影后的完整路径清单。"


class BudgetError(CatamountError):
    code = "E_BUDGET"
    hint = "调大 catalog.max_nodes / max_bytes，或减少挂载的服务器数量。"


class ToolError(CatamountError):
    code = "E_TOOL"
    hint = "工具失败不会污染挂载点；用 `catamount trace` 看单次调用的完整往返。"


class VfsError(CatamountError):
    code = "E_VFS"
    hint = "查看 `vfs.oserror_map` 了解 errno 映射；多数情况是路径未在 catalog 内。"


class AbiError(CatamountError):
    code = "E_ABI"
    hint = "ioctl 帧长度固定 4096 字节；参数上限 8 MiB，超出请改走 stdin。"


class BudgetExceeded(BudgetError):
    """兼容旧名。"""


class CatalogOverflow(BudgetError):
    code = "E_CATALOG_OVERFLOW"
    hint = "服务器的 advertised 目录过大。用 configs/catalog.lean.yaml 收敛模板资源。"


__all__ = [
    "CatamountError",
    "ConfigError",
    "ProtocolError",
    "TransportError",
    "NamespaceError",
    "BudgetError",
    "BudgetExceeded",
    "CatalogOverflow",
    "ToolError",
    "VfsError",
    "AbiError",
]
