# ADR 0003：工具调用走 ioctl 帧协议，不走 HTTP

- 状态：已采纳
- 日期：2026-12-01
- 依赖：ADR 0001

## 背景

文件是只读的，工具调用必须有另一个通道。参数可能 8 MiB，输出可能无限长。
需要支持超时和取消。

## 选项

**A. HTTP 子端点**：`POST /tool/<name>`，body 是参数，响应是输出。

**B. Unix socket + 长度前缀**：`uint32 len` + `payload`。

**C. ioctl 帧协议**：学 FUSE。4096 字节定长帧 + `APPEND`/`RUN`/`NEXT`。

## 决定

选 C。

## 理由

A 要同时处理流式、分块、超时、取消、背压五件事，每件都有坑。而且
它引入一个"端口"概念——在 agent 沙箱里，端口是最容易出问题的一环。

B 是对的，但长度前缀的解析需要状态机，且边界条件（半包、粘包）
要仔细处理。

C 的好处是**每个边界都能穷举**：`1 / 4092 / 4093 / 8192 / 8MiB / EOF 前最后一帧`。
没有"半包"的概念，因为帧是定长的。而且 FUSE 已经证明这个设计在
"文件系统 + 用户态服务"这个形状里能跑几十年。

## 代价

1. **多几次 syscall**。每次调用多 2 次 ioctl（RUN + 收尾的 NEXT）。
   实测 4 次 ioctl 的固定开销约 40 μs，相对于工具本身的耗时可以忽略。
2. **要处理 ioctl 编码**。这就是那个踩了五次的坑（见 `docs/abi.md`）。
3. **需要内核替身**才能在没有 root 的机器上测。`abi/simulator.py` 就是它。

## 怎么验证

```bash
python -m catamount abi numbers     # 三个请求号
python -m catamount abi simulate --bytes 1,4092,4093,8192
python -m catamount eval --suite core   # abi_frame 任务
```

`doctor` 的 `abi ioctl numbers` 项硬断言
`APPEND == 0x50004D70 and NEXT == 0x90004D72 and RUN == 0x00004D71`。
