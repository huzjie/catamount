# -*- coding: utf-8 -*-

"""路径编码时需要特殊照顾的字节与片段。

编码规则（与 mcpfs 文档一字不差地对应）：
  - 不安全的字节、字面量 `%`、字面量 `~` → 大写百分号编码
  - 空组件 → `~empty`
  - 非层级 URI（如 `urn:foo`）→ `~opaque`
  - 点段（`.` / `..`）→ `%2E` / `%2E%2E`
  - 查询串与片段留在末组件，`~suffix` 之后
  - 既是资源又是父的节点，自身字节放 `~value`
  - 过长组件与路径 → SHA-256 命名（保留 8 位十六进制前缀便于人眼扫）
"""
from __future__ import annotations

#: 所有不含 `~` 冲突语义的保留标记。
TILDE_TAGS = (
    "~empty",
    "~opaque",
    "~suffix",
    "~value",
    "~scheme",
    "~server-",
)

#: 需要百分号编码的 ASCII 字节（除字母数字与 `-_.~` 之外的可见字符里最危险的这批）。
RISKY_ASCII = "\"'<>|\\^`{}[]#$&*!?;:@+=,()% \t\n\r"

#: 单组件字节上限。超过就 SHA-256。
MAX_COMPONENT_BYTES = 200

#: 单条相对路径字节上限。
MAX_PATH_BYTES = 3800

#: 加密摘要命名截断后的可读前缀长度。
DIGEST_PREFIX = 8

#: 冲突消解时使用的分隔符（服务器名与工具名之间）。
COLLISION_SEP = ":"

#: 顶层目录名（固定，不参与编码）。
TOP = ("search", "tools", "resources", "skills")

__all__ = [
    "TILDE_TAGS",
    "RISKY_ASCII",
    "MAX_COMPONENT_BYTES",
    "MAX_PATH_BYTES",
    "DIGEST_PREFIX",
    "COLLISION_SEP",
    "TOP",
]
