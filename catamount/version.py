# -*- coding: utf-8 -*-

"""版本与构建元信息。

版本号是语义化的：major 变更意味着磁盘布局（namespace 编码规则）不兼容。
"""

__version__ = "1.0.0"
__build__ = "20261207"
__protocol__ = "mcp-2026-11"

VERSION_TUPLE = tuple(int(x) for x in __version__.split("."))


def version_string(with_build: bool = True) -> str:
    """返回用于 `--version` 与状态行的一行版本串。"""
    if with_build:
        return f"catamount {__version__}+{__build__} ({__protocol__})"
    return f"catamount {__version__}"


def compatible(other: str) -> bool:
    """判断另一个版本串是否与当前磁盘布局兼容（只看 major）。"""
    try:
        major = int(str(other).split(".")[0])
    except (TypeError, ValueError):
        return False
    return major == VERSION_TUPLE[0]


__all__ = [
    "__version__",
    "__build__",
    "__protocol__",
    "VERSION_TUPLE",
    "version_string",
    "compatible",
]
