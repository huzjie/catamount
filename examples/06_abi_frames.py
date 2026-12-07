# -*- coding: utf-8 -*-
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

"""帧协议：4096 字节定长帧的往返 + ioctl 请求号。

    python examples/06_abi_frames.py

注意 `seal_append` 只接**单帧**（≤4092 字节）；要发更大的载荷必须先
`split_frames` 切成多帧。这两个函数的边界不同，混用会 ValueError——
这是本项目的真实坑之一。
"""
from catamount.abi.frame import encode_frame, read_all, seal_append, split_frames
from catamount.abi.ioctl import build_append_frame, decode_ioctl_number, ioctl_numbers
from catamount.data import constants as C


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass

    print(f"FRAME_BYTES   = {C.FRAME_BYTES}")
    print(f"FRAME_PAYLOAD = {C.FRAME_PAYLOAD}")
    print()
    print("ioctl 请求号（方向段取值 1=WRITE 落 bit30，2=READ 落 bit31）：")
    for name, value in ioctl_numbers().items():
        dec = decode_ioctl_number(value)
        print(f"  {name:<7} 0x{value:08x}  dir={dec['direction'] or 'none':<16} "
              f"size={dec['size']:<6} nr=0x{dec['nr']:02x}")
    print()

    print("单帧（seal_append 补零到 4096）：")
    for n in (0, 1, 100, 4092):
        frame = seal_append(b"a" * n)
        print(f"  {n:>5} B 净荷 → {len(frame)} B 帧")
    print()

    print("多帧往返（split_frames / read_all）：")
    bad = 0
    for n in (0, 1, 100, 4092, 4093, 8192, 20000):
        payload = bytes((i * 7) % 256 for i in range(n))
        blob = split_frames(payload)
        back, frames = read_all(blob)
        ok = back == payload
        if not ok:
            bad += 1
        print(f"  {n:>6} B → {len(blob):>6} B / {frames:>3} 帧  {'OK' if ok else 'FAIL'}")
    print()

    print("单帧上限的硬边界：")
    over = C.FRAME_PAYLOAD + 1
    try:
        seal_append(b"x" * over)
    except ValueError as exc:
        print(f"  seal_append({over} B) 正确拒绝：{exc}")
    else:
        print(f"  seal_append({over} B) 没报错 —— 上限没生效？")
        bad += 1
    print()

    info = build_append_frame(b"x" * 100)
    print(f"单帧余量：{info['headroom']} B（100 B payload 时，上限 {C.FRAME_PAYLOAD}）")
    print()

    eof = encode_frame(b"", eof=True)
    print(f"EOF 帧：{len(eof)} B（全零），read_all 见到它就停")
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
