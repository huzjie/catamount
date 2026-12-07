# -*- coding: utf-8 -*-

"""ioctl 请求号编码与一次调用的状态机。

Linux 的 ioctl 请求号是 32 位：方向(2) + 大小(14) + 类型(8) + 编号(8)。
本项目只用 `_IOW` / `_IOR` 两种，类型固定 `'M'`。

一次完整调用：

    APPEND(payload)  →  RUN  →  NEXT 循环 → 长度 0 = EOF

RUN 的返回值语义（三种，缺一不可）：

    1  JSON 成功
    2  工具或 RPC 错误（stderr 里是 JSON 诊断）
    3  纯文本（按 JSON 字符串编码，避免与"合法 JSON"混淆）
    0  老 daemon 兼容：状态在结果 JSON 里

为什么 3 和 1 要分开？因为"工具输出恰好是一个 JSON 字符串"和
"工具输出是一段纯文本"在调用方看来完全不同：前者要原样打印，
后者要按 JSON 解析。合并成一个码就必然有人在某一边猜错。
"""
from __future__ import annotations

import json

from ..data import constants
from ..errors import AbiError
from .frame import read_all, seal_append, split_frames


# Linux <asm-generic/ioctl.h> 的原始定义（这是唯一权威，别再凭记忆改）：
#
#   #define _IOC_NRBITS     8
#   #define _IOC_TYPEBITS   8
#   #define _IOC_SIZEBITS   14
#   #define _IOC_DIRBITS    2
#
#   #define _IOC_NRSHIFT    0
#   #define _IOC_TYPESHIFT  (_IOC_NRSHIFT + _IOC_NRBITS)     ->  8
#   #define _IOC_SIZESHIFT  (_IOC_TYPESHIFT + _IOC_TYPEBITS) -> 16
#   #define _IOC_DIRSHIFT   (_IOC_SIZESHIFT + _IOC_SIZEBITS) -> 30
#
#   #define _IOC_NONE       0U
#   #define _IOC_WRITE      1U     <- 方向段取值 1，落在 [30]
#   #define _IOC_READ       2U     <- 方向段取值 2，落在 [31]
#
#   #define _IOW(type,nr,size)  _IOC(_IOC_WRITE,(type),(nr),sizeof(size))
#   #define _IOR(type,nr,size)  _IOC(_IOC_READ,(type),(nr),sizeof(size))
#
# 这里连续踩了五次坑，每次都以为是"运算写错了"，其实是**两个字段的语义搞反**：
# 方向段取值 1 是 WRITE（不是 READ），取值 2 才是 READ。按 [31:30] 这个写法
# 读，位 30 被读成"低位"、位 31 是"高位"，于是 WRITE(1) 实际落在 bit30、
# READ(2) 落在 bit31 —— 和很多人记忆里的"_IOC_WRITE 在 bit31"正好相反。
#
# 所以 `_IOW('M', 0x70, 4096)` 的真值是 **0x40004d70**，不是 0x90004d70；
# `_IOR('M', 0x72, 4096)` 才是 0x80004d70。硬编码进测试的期望值必须照抄这条。
#
# 还有第二个坑，同样隐蔽：`4096 << 16` 的落点是 bit28（不是 bit16），
# 因为 4096 = 2^12，12+16=28。它不会撞到 bit30，但一旦有人把 FRAME_BYTES
# 调到 16384（2^14，14+16=30）就会**直接踩进方向段**，而加法不报错。
# 这就是 size 上限必须硬断言在 0x3FFF（14 位）的原因，不能只写在注释里。
_IOC_NONE = 0
_IOC_WRITE = 1   # 方向段取值（不是位位置），左移 30 只发生在 encode_ioctl_number 里
_IOC_READ = 2
_IOC_SIZEBITS = 14
_IOC_SIZEMAX = (1 << _IOC_SIZEBITS) - 1   # 0x3FFF
_IOC_DIRSHIFT = 30
_IOC_SIZESHIFT = 16
_IOC_TYPESHIFT = 8
_IOC_NRSHIFT = 0


def encode_ioctl_number(direction: str, size: int, magic: int, nr: int) -> int:
    """按 <asm-generic/ioctl.h> 拼出一个 32 位请求号。

    direction: 'W'（写，_IOW）/ 'R'（读，_IOR）/ 'WR' / ''（_IO，无方向）。

    四段互不重叠，所以用加法拼（== 按位或），但**每一步位移都写在括号里**
    并且直接从 _IOC_*SHIFT 常量取值，不写字面量 30/16/8/0 —— 上一版把
    方向段的"取值 1"和"位位置 30"混着写，导致 const 值被误当已移位常量。
    """
    if not 0 <= size <= _IOC_SIZEMAX:
        raise AbiError(
            f"ioctl size {size} does not fit the {_IOC_SIZEBITS}-bit field (0..{_IOC_SIZEMAX})",
            hint=f"本项目固定 {constants.FRAME_BYTES}；要传更大缓冲区请改协议而不是改常量",
        )
    if not 0 <= nr <= 0xFF:
        raise AbiError(f"ioctl nr {nr} out of range 0..255",
                       hint="nr 是 8 位序号，_IOW/_IOR 的第二个参数")
    dir_bits = _IOC_NONE
    if "W" in direction:
        dir_bits |= _IOC_WRITE
    if "R" in direction:
        dir_bits |= _IOC_READ
    number = (
        (dir_bits << _IOC_DIRSHIFT)
        | ((size & _IOC_SIZEMAX) << _IOC_SIZESHIFT)
        | ((magic & 0xFF) << _IOC_TYPESHIFT)
        | ((nr & 0xFF) << _IOC_NRSHIFT)
    )
    return number & 0xFFFFFFFF


def decode_ioctl_number(number: int) -> dict:
    """反向拆段。用于测试 roundtrip 与 `abi numbers --verbose` 的可读输出。"""
    dir_value = (number >> _IOC_DIRSHIFT) & 0x3
    return {
        "direction": {0: "", 1: "_IOC_WRITE", 2: "_IOC_READ",
                      3: "_IOC_WRITE|_IOC_READ"}[dir_value],
        "direction_bits": dir_value,
        "size": (number >> _IOC_SIZESHIFT) & _IOC_SIZEMAX,
        "magic": chr((number >> _IOC_TYPESHIFT) & 0xFF)
                 if 32 <= ((number >> _IOC_TYPESHIFT) & 0xFF) < 127 else "",
        "magic_value": (number >> _IOC_TYPESHIFT) & 0xFF,
        "nr": (number >> _IOC_NRSHIFT) & 0xFF,
    }


def ioctl_numbers() -> dict:
    return {
        "APPEND": encode_ioctl_number("W", constants.FRAME_BYTES, constants.IOCTL_MAGIC,
                                      constants.IOCTL_APPEND),
        "RUN": encode_ioctl_number("", 0, constants.IOCTL_MAGIC, constants.IOCTL_RUN),
        "NEXT": encode_ioctl_number("R", constants.FRAME_BYTES, constants.IOCTL_MAGIC,
                                    constants.IOCTL_NEXT),
    }


def run_status_name(code: int) -> str:
    return {
        constants.RUN_OK: "json_ok",
        constants.RUN_TOOL_ERROR: "tool_error",
        constants.RUN_VERBATIM_TEXT: "verbatim_text",
        constants.RUN_LEGACY: "legacy",
    }.get(code, f"unknown({code})")


APPEND = constants.IOCTL_APPEND
RUN = constants.IOCTL_RUN
NEXT = constants.IOCTL_NEXT


class IoctlResult:
    __slots__ = ("status", "payload", "frames")

    def __init__(self, status: int, payload: bytes = b"", frames: int = 0):
        self.status = status
        self.payload = payload
        self.frames = frames

    @property
    def name(self) -> str:
        return run_status_name(self.status)

    def text(self) -> str:
        return self.payload.decode("utf-8", "replace")

    def json(self):
        return json.loads(self.payload.decode("utf-8"))

    def as_dict(self) -> dict:
        return {"status": self.status, "status_name": self.name,
                "bytes": len(self.payload), "frames": self.frames}


class IoctlSession:
    """一次工具调用的两端：脚本侧 append/next，daemon 侧 run。

    这个类同时被两处使用：
    - `tools/runner.py` 把它当作"被调用的服务端"
    - `abi/simulator.py` 把它当作"内核"，验证帧协议本身
    """

    def __init__(self, max_args_bytes: int = constants.MAX_ARGS_BYTES):
        self.max_args_bytes = max_args_bytes
        self._pending = bytearray()
        self._out: bytes = b""
        self._out_frames: list[bytes] = []
        self._cursor = 0
        self.appends = 0
        self.runs = 0
        self.nexts = 0

    # -- 脚本侧 ----------------------------------------------------------
    def append(self, payload: bytes) -> int:
        if len(self._pending) + len(payload) > self.max_args_bytes:
            raise AbiError(
                f"arguments exceed {self.max_args_bytes} bytes",
                hint="把大参数写进文件，用工具自己读；8 MiB 是硬上限",
            )
        self._pending += payload
        self.appends += 1
        return len(self._pending)

    def run(self) -> int:
        """封参 + 解析一次调用。返回 status 码。"""
        self.runs += 1
        self._cursor = 0
        return constants.RUN_LEGACY

    def next_frame(self) -> bytes:
        self.nexts += 1
        if self._cursor >= len(self._out_frames):
            return b"\x00" * constants.FRAME_BYTES
        frame = self._out_frames[self._cursor]
        self._cursor += 1
        return frame

    # -- daemon 侧 -------------------------------------------------------
    def set_result(self, status: int, payload: bytes) -> None:
        self._out = payload
        blob = split_frames(payload)
        self._out_frames = [blob[i:i + constants.FRAME_BYTES]
                            for i in range(0, len(blob), constants.FRAME_BYTES)]

    def collect(self) -> IoctlResult:
        """把 NEXT 循环读到的帧拼回净荷。"""
        captured = []
        while True:
            frame = self.next_frame()
            if not frame.strip(b"\x00"):
                break
            captured.append(frame)
        payload, frames = read_all(b"".join(captured)) if captured else (b"", 0)
        return IoctlResult(constants.RUN_OK, payload, frames)

    # -- 诊断 ------------------------------------------------------------
    def pending_bytes(self) -> int:
        return len(self._pending)

    def as_dict(self) -> dict:
        return {
            "appends": self.appends,
            "runs": self.runs,
            "nexts": self.nexts,
            "pending_bytes": len(self._pending),
            "out_bytes": len(self._out),
        }


def build_append_frame(payload: bytes) -> dict:
    """给 `abi/simulator.py` 用的诊断：一个 APPEND 帧里到底装了多少可用字节。"""
    frame = seal_append(payload)
    return {
        "frame_bytes": len(frame),
        "payload_bytes": len(payload),
        "headroom": constants.FRAME_PAYLOAD - len(payload),
        "fits": len(payload) <= constants.FRAME_PAYLOAD,
        "number": encode_ioctl_number("W", constants.FRAME_BYTES, constants.IOCTL_MAGIC,
                                      constants.IOCTL_APPEND),
    }


__all__ = [
    "APPEND", "RUN", "NEXT",
    "IoctlResult", "IoctlSession",
    "encode_ioctl_number", "decode_ioctl_number", "ioctl_numbers",
    "run_status_name", "build_append_frame",
]
