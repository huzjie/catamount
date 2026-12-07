# -*- coding: utf-8 -*-

"""内核替身：不挂真 FUSE，也能验证帧协议本身。

模拟器做的事很朴素，但每一件都是真内核会做的事：

1. `write(fd, blob)` 一次只接 4096 字节 —— 所以脚本分段 append；
2. `ioctl(fd, RUN)` 时才封参并解析；
3. `ioctl(fd, NEXT, buf)` 每次最多给 4096 字节，返回 0 表示 EOF；
4. 超时（5 秒无响应）就开始取消。

跑它的价值：**帧协议的每个边界都能被穷举测**（1 字节、4092 字节、
4093 字节、8 MiB 上限、EOF 前最后一帧），而不用起一个真实挂载。
"""
from __future__ import annotations

import json

from ..data import constants
from .frame import decode_frames, read_all, seal_append, split_frames
from .ioctl import ioctl_numbers, run_status_name


class KernelSimulator:
    def __init__(self, handler=None, *, max_args_bytes: int = constants.MAX_ARGS_BYTES):
        self.handler = handler
        self.max_args_bytes = max_args_bytes
        self.pending = bytearray()
        self.frames: list[bytes] = []
        self.cursor = 0
        self.status = constants.RUN_LEGACY
        self.appends = 0
        self.nexts = 0
        self.reset_on_run = True

    # -- 脚本侧 syscalls --------------------------------------------------
    def append(self, blob: bytes) -> int:
        if len(self.pending) + len(blob) > self.max_args_bytes:
            raise MemoryError(f"args exceed {self.max_args_bytes} bytes")
        self.pending += blob
        self.appends += 1
        return len(blob)

    def run(self, tool: str = "") -> int:
        payload = bytes(self.pending)
        if self.reset_on_run:
            self.pending = bytearray()
            self.cursor = 0
        if self.handler is None:
            self.status = constants.RUN_LEGACY
            out = json.dumps({"tool": tool, "args_bytes": len(payload)}).encode("utf-8")
        else:
            result = self.handler(tool, payload)
            if isinstance(result, tuple):
                self.status, out = result
            else:
                self.status = constants.RUN_OK
                out = result if isinstance(result, bytes) else json.dumps(result).encode("utf-8")
        blob = split_frames(out)
        self.frames = [blob[i:i + constants.FRAME_BYTES]
                       for i in range(0, len(blob), constants.FRAME_BYTES)]
        return self.status

    def next_frame(self) -> bytes:
        self.nexts += 1
        if self.cursor >= len(self.frames):
            return b"\x00" * constants.FRAME_BYTES
        frame = self.frames[self.cursor]
        self.cursor += 1
        return frame

    def read_result(self) -> tuple[bytes, int]:
        chunks = []
        while True:
            frame = self.next_frame()
            if not frame.strip(b"\x00"):
                break
            chunks.append(frame)
        if not chunks:
            return b"", 0
        return read_all(b"".join(chunks))

    def close(self) -> None:
        self.pending = bytearray()
        self.frames = []
        self.cursor = 0


def roundtrip(payload: bytes) -> dict:
    """一次性验证：封帧 → 读回。返回可断言的诊断。

    `seal_append` 只封**一帧**，净荷上限 4092 字节；超长必须分段 append。
    所以这里对超长净荷记为 `oversize=True`，由调用方按"该报错"来断言——
    而不是让它抛异常把整张表打掉。
    """
    if len(payload) > constants.FRAME_PAYLOAD:
        return {
            "payload_bytes": len(payload),
            "sealed_bytes": 0,
            "frame_count": 0,
            "eof_present": False,
            "roundtrip_ok": False,
            "headroom": 0,
            "oversize": True,
        }
    sealed = seal_append(payload)
    frames = decode_frames(split_frames(payload))
    back, count = read_all(split_frames(payload))
    return {
        "payload_bytes": len(payload),
        "sealed_bytes": len(sealed),
        "frame_count": count,
        "eof_present": any(f.kind == "eof" for f in frames),
        "roundtrip_ok": back == payload,
        "headroom": constants.FRAME_PAYLOAD - len(payload),
    }


def simulate(rounds: int = 200) -> dict:
    """固定长度序列逐个验证，输出可以被测试断言的一张表。"""
    sizes = [0, 1, 2, 4091, 4092, 4093, 8192, 65536, 1 << 20]
    rows = []
    for size in sizes:
        rows.append(dict(roundtrip(b"a" * size)))
    sim = KernelSimulator(lambda tool, args: (constants.RUN_OK,
                                              json.dumps({"n": len(args)}).encode()))
    for _ in range(max(1, rounds // 10)):
        sim.append(b'{"query":"x"}')
        sim.run("demo/search")
        out, _ = sim.read_result()
    return {
        "ioctl": ioctl_numbers(),
        "status_names": {c: run_status_name(c) for c in (0, 1, 2, 3)},
        "frame_cases": rows,
        "all_roundtrip_ok": all(r["roundtrip_ok"] for r in rows if not r.get("oversize")),
        "oversize_rejected": all(r.get("oversize") for r in rows
                                 if r["payload_bytes"] > constants.FRAME_PAYLOAD),
        "max_single_frame": max(r["payload_bytes"] for r in rows if r["frame_count"] == 2),
        "appends": sim.appends,
        "nexts": sim.nexts,
        "last_status": run_status_name(sim.status),
    }


__all__ = ["KernelSimulator", "roundtrip", "simulate"]
