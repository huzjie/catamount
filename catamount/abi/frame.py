# -*- coding: utf-8 -*-

"""固定 4096 字节的帧编解码。

帧布局（与 README 的 ABI 表逐字对应）：

    APPEND:  [4 字节小端净荷长度][≤4092 字节 JSON]
    NEXT:    [≤4096 字节的紧凑 JSON 分片]，长度 0 表示 EOF

为什么固定 4096？因为 `_IOW('M', 0x70, char[4096])` 里写的就是 4096。
内核在两个进程之间拷的是**定长帧**，所以编码器必须能回答"这一个帧里
究竟有多少有效字节"——这就是那个 4 字节前缀唯一的作用。

坑（真踩过）：把小端长度写成了大端。表现是"参数短的时候能跑、参数一长就
截断"，而且不报错——长度被解释成一个巨大的数，调用方就以为还有更多数据。

第二个坑（更坏，会静默损坏数据）：NEXT 帧原本**没有**长度前缀，解码时靠
`chunk.rstrip(b"\x00")` 去掉尾部补零。于是净荷末尾的 `\x00` 会被当成 padding
丢掉：

    b"abc\x00" → 往返后变成 b"abc"
    b"\x00"    → 往返后变成 b""

二进制资源（图片、gzip、任何以 0 结尾的二进制）一定会撞上。正确做法是
每帧都带 4 字节长度前缀——**补零是 padding，不能靠"猜"区分**。
"""
from __future__ import annotations

import struct

from ..data import constants

FRAME_BYTES = constants.FRAME_BYTES
_HEADER = struct.Struct("<I")


class Frame:
    __slots__ = ("kind", "payload", "seq")

    def __init__(self, kind: str, payload: bytes = b"", seq: int = 0):
        self.kind = kind
        self.payload = payload
        self.seq = seq

    @property
    def size(self) -> int:
        return len(self.payload)

    def as_dict(self) -> dict:
        return {"kind": self.kind, "bytes": self.size, "seq": self.seq}


def encode_frame(payload: bytes, *, eof: bool = False) -> bytes:
    """把一个净荷片编码成 4096 字节定长帧：`[4B 小端长度][净荷][补零]`。

    **每帧都带长度前缀**，不靠"去掉尾部零字节"推断边界。原因见模块
    docstring 的第二个坑：净荷末尾可能真的是 `\\x00`。
    """
    if eof:
        return b"\x00" * FRAME_BYTES
    chunk = payload[:constants.FRAME_PAYLOAD]
    return (_HEADER.pack(len(chunk)) + chunk).ljust(FRAME_BYTES, b"\x00")


def seal_append(payload: bytes) -> bytes:
    """APPEND 帧：4 字节小端长度 + 净荷，整帧补齐到 4096。"""
    if len(payload) > constants.FRAME_PAYLOAD:
        raise ValueError(
            f"append payload {len(payload)}B exceeds {constants.FRAME_PAYLOAD}B frame"
        )
    body = _HEADER.pack(len(payload)) + payload
    return body.ljust(FRAME_BYTES, b"\x00")


def decode_frames(blob: bytes) -> list[Frame]:
    """按 4096 切片，用帧头长度切出净荷；全零帧（长度 0 且全零）视为 EOF。

    判据必须是"**整帧为零** → EOF"，而不是"长度字段为 0"：一个合法的
    空数据帧（长度 0）和 EOF 帧在字节上完全一样，所以协议约定空载荷
    不单独发帧——`split_frames` 对空净荷只发一个 EOF 帧。
    """
    if len(blob) % FRAME_BYTES:
        raise ValueError(f"blob length {len(blob)} is not a multiple of {FRAME_BYTES}")
    out: list[Frame] = []
    for seq, off in enumerate(range(0, len(blob), FRAME_BYTES)):
        chunk = blob[off:off + FRAME_BYTES]
        if not chunk.strip(b"\x00"):
            out.append(Frame("eof", b"", seq))
            break
        declared = _HEADER.unpack(chunk[:4])[0]
        if declared > constants.FRAME_PAYLOAD:
            raise ValueError(
                f"frame {seq} declares {declared}B payload, "
                f"max {constants.FRAME_PAYLOAD}B"
            )
        out.append(Frame("data", chunk[4:4 + declared], seq))
    return out


def split_frames(payload: bytes) -> bytes:
    """把任意长度的净荷切成多帧并追加 EOF 帧。

    空净荷只发一个 EOF 帧（不发光秃秃的空数据帧），否则解码端无法把
    "空载荷" 和 "结束" 区分开。
    """
    out = bytearray()
    view = memoryview(payload)
    for off in range(0, len(payload), constants.FRAME_PAYLOAD):
        piece = bytes(view[off:off + constants.FRAME_PAYLOAD])
        out += encode_frame(piece)
    out += encode_frame(b"", eof=True)
    return bytes(out)


def read_all(blob: bytes) -> tuple[bytes, int]:
    """把多帧读成一份净荷，返回 (payload, frame_count)。"""
    frames = decode_frames(blob)
    payload = b"".join(f.payload for f in frames if f.kind == "data")
    return payload, len(frames)


def frame_stats(blob: bytes) -> dict:
    frames = decode_frames(blob)
    data = [f for f in frames if f.kind == "data"]
    return {
        "frames": len(frames),
        "data_frames": len(data),
        "payload_bytes": sum(f.size for f in data),
        "eof_present": any(f.kind == "eof" for f in frames),
        "utilization": round(sum(f.size for f in data) / max(1, len(data) * FRAME_BYTES), 4),
    }


__all__ = [
    "FRAME_BYTES",
    "Frame",
    "encode_frame",
    "seal_append",
    "decode_frames",
    "split_frames",
    "read_all",
    "frame_stats",
]
