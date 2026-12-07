# -*- coding: utf-8 -*-

"""catamount — 把 MCP 服务器挂成只读文件系统。

一句话架构：

    MCP 服务器  --discover-->  catalog（节点树）
    catalog     --project-->   POSIX 路径命名空间
    工具节点     --compile-->  可执行 Bash 脚本（help 内嵌为字面量）
    脚本执行     --ioctl-->    APPEND / RUN / NEXT 帧协议 → VFS → MCP 调用

三个不变式（写代码时反复回来对一遍）：
1. 挂载点只读。唯一"写"的路径是执行 tools/ 下的脚本。
2. 发现只发生一次。名字变化要 remount，不做后台刷新——刷新会让 inode 漂移。
3. 每个错误都能给出下一步动作。没有 EIO 兜底。
"""
from __future__ import annotations

from . import data, errors, version
from .errors import CatamountError
from .version import __version__, version_string

#: 顶层 API 只暴露这两个入口函数；其余一律走 CLI 或子模块。
#: 延迟导入：让 `catamount version` 这种零依赖命令不必拉起整个 catalog。
def mount(*args, **kwargs):
    from .vfs import mount as _mount

    return _mount(*args, **kwargs)


def discover(*args, **kwargs):
    from .catalog import discover as _discover

    return _discover(*args, **kwargs)


__all__ = [
    "CatamountError",
    "data",
    "errors",
    "version",
    "version_string",
    "__version__",
    "mount",
    "discover",
]
