# -*- coding: utf-8 -*-

"""ioctl 帧协议 —— 挂载点与执行脚本之间的唯一通道。"""
from .frame import (
    FRAME_BYTES,
    Frame,
    decode_frames,
    encode_frame,
    read_all,
    seal_append,
    split_frames,
)
from .ioctl import (
    APPEND,
    NEXT,
    RUN,
    IoctlResult,
    IoctlSession,
    encode_ioctl_number,
    ioctl_numbers,
    run_status_name,
)

__all__ = [
    "FRAME_BYTES",
    "Frame",
    "encode_frame",
    "decode_frames",
    "split_frames",
    "seal_append",
    "read_all",
    "APPEND",
    "RUN",
    "NEXT",
    "IoctlResult",
    "IoctlSession",
    "encode_ioctl_number",
    "ioctl_numbers",
    "run_status_name",
]
