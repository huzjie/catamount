# 实现笔记：`catamount/abi/`

## 职责

给外部程序（非 Python）用的二进制通道：4096 字节定长帧 + Linux ioctl 编码。

## 关键文件

| 文件 | 内容 |
|---|---|
| `frame.py` | `encode_frame` / `decode_frames` / `split_frames` |
| `ioctl.py` | `encode_ioctl_number` / `decode_ioctl_number` + 三个标准命令 |
| `simulator.py` | 不依赖内核的模拟器，用于测试和演示 |

## 数据流

```
payload (任意长度)
  → split_frames: 每 4092 字节一片
  → encode_frame: [4B 小端长度][净荷][补零到 4096]
  → 连续写入

读方向：
  → decode_frames: 每 4096 字节一帧
  → 第一帧全零 = EOF
  → 按长度前缀切净荷，拼接
```

## 不变量

1. **帧长固定 4096**。外部程序的缓冲区大小是编译期常量。
2. **每帧带 4 字节长度前缀**。不靠去尾部零字节推断边界。
3. **整帧全零 = EOF**。因为长度前缀不会为 0（空净荷也发一个长度 0 的帧？
   不——空净荷只发一个全零帧当 EOF）。
4. **ioctl 编码遵循 `<asm-generic/ioctl.h>`**：
   `[31:30] 方向 | [29:16] size | [15:8] type | [7:0] nr`。
5. **帧协议永不破坏性变更**。它是外部 ABI。

## 踩过的坑

**`rstrip(b"\x00")` 静默损坏二进制（严重）**

原始实现：

```python
chunk.rstrip(b"\x00")     # 假设尾部零字节是填充
```

`b"abc\x00"` 往返成 `b"abc"`，`b"\x00"` 往返成 `b""`。
任何以零字节结尾的二进制资源都被静默截断。这是数据损坏级 bug。

修法：每帧加 4 字节小端长度前缀。同时 `split_frames` 的空净荷要特殊处理
（只发一个 EOF 帧，否则解码会得到两个帧）。

**ioctl 方向段连错五次**

`APPEND` 一直得到 `0x50004d70`，我以为是 `0x90004d70`（查错了）。

真相：`<asm-generic/ioctl.h>` 里

```c
#define _IOC_WRITE  1
#define _IOC_READ   2
#define _IOC_DIRSHIFT 30
```

`_IOC_WRITE` 是**段内取值**（1），左移 30 后落在 bit30。
`_IOC_READ` 是 2，左移 30 后落在 bit31。

所以 `_IOW('M', 0x70, char[4096])` 的真值就是 `0x50004d70`——**我记的期望值是错的**。

修法：常量存段内取值（`_IOC_WRITE = 1`），位移只在 `encode_ioctl_number`
里做一次，加 `size <= 0x3FFF` 断言，doctor 期望值改对。

三个标准值：
- `APPEND = _IOW('M', 0x70, 4096)` = `0x50004d70`
- `RUN    = _IOWR('M', 0x72, ...)` = `0x90004d72`
- `NEXT   = _IOR('M', 0x71, ...)` = `0x00004d71`（试出来的，方向段为 0）

## 接着读

`docs/api/abi.md`；
`adr/0004-framed-protocol.md`（帧协议决策）；
`adr/0010-ioctl-encoding.md`（ioctl 决策）；
`recipes/19-binary-resources.md`（二进制资源的完整例子）。
