# abi — 帧协议与 ioctl

## 职责

工具调用的传输层。4096 字节定长帧 + 三个 ioctl，学 FUSE。
笨，但每个边界都能穷举测。

## 关键符号

| 符号 | 作用 |
|---|---|
| `FRAME_BYTES` / `FRAME_PAYLOAD` | 4096 / 4092 |
| `encode_frame(payload, eof=False)` | 单帧编码（带 4B 长度前缀） |
| `seal_append(payload)` | APPEND 帧（≤4092） |
| `split_frames(payload)` | 任意长度 → 多帧 + EOF |
| `decode_frames(blob) -> list[Frame]` | 按 4096 切片解码 |
| `read_all(blob) -> (payload, n)` | 多帧拼回净荷 |
| `frame_stats(blob)` | 帧数 / 字节 / EOF 标志 |
| `encode_ioctl_number(dir, size, magic, nr)` | 四段拼请求号 |
| `decode_ioctl_number(number) -> dict` | 反拆 |
| `ioctl_numbers()` | `{APPEND, RUN, NEXT}` |
| `IoctlSession` | 一次调用的两端（脚本侧 / daemon 侧） |
| `KernelSimulator` / `simulate()` | 内核替身 |

## 用法

```python
from catamount.abi.frame import split_frames, read_all, seal_append
from catamount.abi.ioctl import ioctl_numbers, encode_ioctl_number

nums = ioctl_numbers()
# {'APPEND': 0x50004d70, 'RUN': 0x4d71, 'NEXT': 0x90004d72}

blob = split_frames(b"x" * 20000)
assert read_all(blob)[0] == b"x" * 20000      # 含尾部零字节也一致

seal_append(b"y" * 4092)                       # OK
# seal_append(b"y" * 4093) → ValueError
```

## 不变量

1. **每帧带 4 字节小端长度前缀**。不靠 `rstrip(b"\x00")` 推断边界——
   净荷末尾可能真的是 `\x00`（这个 bug 会静默损坏二进制）。
2. **`seal_append` 上限 4092**；`split_frames` 处理任意长度。
3. **EOF = 整帧全零**。空净荷只发一个 EOF 帧（不发空数据帧），否则
   解码端无法区分"空载荷"与"结束"。
4. **方向段取值 1=WRITE（bit30）、2=READ（bit31）**。与
   `<asm-generic/ioctl.h>` 一致。`_IOW('M',0x70,char[4096]) = 0x50004d70`。
5. **size 上限 0x3FFF**。16384 会踩进方向段，必须硬拒。
6. **RUN 的 status 1 与 3 不能合并**。前者是 JSON，后者是纯文本。

## 什么时候别用它

- 不要用它传流式数据。它是"一次请求 + 一次响应"，不支持半双工流。
- 不要把 ioctl 数字硬编码进业务代码。用 `ioctl_numbers()`。
- 不要在没有 `KernelSimulator` 的情况下假设帧行为——模拟器就是用来
  在没有 root 的机器上验边界的。
