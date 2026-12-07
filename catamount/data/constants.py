# -*- coding: utf-8 -*-

"""全项目共用的常量。

这些数字不是随便定的，每一个都对应一条真实约束，改动前先读注释。
"""
from __future__ import annotations

#: ioctl 单帧字节数。Linux 内核 vfs 层的字符缓冲上限就是 4096，
#: 与 `_IOW('M', 0x70, char[4096])` 的编码完全一致。
FRAME_BYTES = 4096

#: 单帧里可承载的 JSON 净荷 = 帧长 - 4 字节小端长度前缀。
FRAME_PAYLOAD = FRAME_BYTES - 4

#: 单次工具调用的参数总量上限（8 MiB）。超过就说明参数该走文件。
MAX_ARGS_BYTES = 8 << 20

#: 一个挂载点里所有服务器共享的 catalog 预算（64 MiB）。
CATALOG_BUDGET_BYTES = 64 << 20

#: 投影节点数上限（262144）。共享前缀会让估算大于真实 inode 数，这是承认的误差。
MAX_PROJECTED_NODES = 262144

#: 资源/技能指纹缓存：条目数与字节上限。
CACHE_MAX_ENTRIES = 256
CACHE_MAX_BYTES = 16 << 20

#: 默认 TTL 30 秒；服务器给的 ttlMs 更短则优先。
DEFAULT_TTL_MS = 30_000

#: 每个服务器最多同时 watch 8 个可缓存 URI。
MAX_SUBSCRIPTIONS = 8

#: 工具 help 文本上限 64 KiB。超了只打短用法。
MAX_HELP_BYTES = 64 << 10

#: Streamable HTTP 单条响应体 / SSE 事件上限 16 MiB。
MAX_HTTP_BODY = 16 << 20

#: 服务器 5 秒无响应即开始取消。
CANCEL_AFTER_MS = 5_000

#: 服务器名落在这些保留字上时，顶层目录加 `~server-` 前缀。
RESERVED_SERVER_NAMES = frozenset({"search", "tools", "resources", "skills"})

#: 工具默认超时（秒）与模型可选区间。
DEFAULT_TOOL_TIMEOUT_S = 120
MIN_TOOL_TIMEOUT_S = 1
MAX_TOOL_TIMEOUT_S = 86_400

#: 顶层固定节点名。
ROOT_FIXED = ("search", "tools", "resources", "skills")

#: 各 ioctl 请求号（与 README 的 ABI 表逐字对应）。
IOCTL_APPEND = 0x70
IOCTL_RUN = 0x71
IOCTL_NEXT = 0x72
IOCTL_MAGIC = ord("M")

#: RUN 的返回码语义。
RUN_OK = 1
RUN_TOOL_ERROR = 2
RUN_VERBATIM_TEXT = 3
RUN_LEGACY = 0

#: 名字编码时用的上位十六进制字母表。
HEX_UPPER = "0123456789ABCDEF"

#: 路径分隔符（永远用 POSIX 的 `/`，即使跑在 Windows 上）。
SEP = "/"

#: 默认编码。
ENCODING = "utf-8"

__all__ = [name for name in dir() if name.isupper()]
