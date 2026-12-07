# ioctl 帧协议

## 为什么不用 HTTP

工具调用的形状是「送进去可能 8 MiB 参数，拿回来可能无限长输出」。
HTTP 能做，但要同时处理：流式、分块、超时、取消、背压。四件事各有各的坑。

catamount 选了更笨的一条：**4096 字节定长帧 + 三个 ioctl**。笨的代价是
每次调用多几次 syscall；好处是每个边界都能被穷举测。

## 三个请求号

| 名字 | C 宏 | 值 |
|---|---|---|
| `APPEND` | `_IOW('M', 0x70, char[4096])` | `0x50004d70` |
| `RUN` | `_IO('M', 0x71)` | `0x00004d71` |
| `NEXT` | `_IOR('M', 0x72, char[4096])` | `0x90004d72` |

```bash
python -m catamount abi numbers
```

## 四段编码

`<asm-generic/ioctl.h>` 的定义（唯一权威）：

```
[31:30] direction   _IOC_NONE=0  _IOC_WRITE=1  _IOC_READ=2
[29:16] size        14 位，最大 16383
[15:8]  type        8 位，本项目 'M' = 0x4d
[7:0]   nr          8 位
```

**取值 1 是 WRITE，落在 bit30；取值 2 是 READ，落在 bit31。**
这与很多人的记忆相反（很多人记得"WRITE 在 bit31"）。验证：

```python
from catamount.abi.ioctl import encode_ioctl_number
assert encode_ioctl_number("W", 4096, 0x4D, 0x70) == 0x50004D70
assert encode_ioctl_number("R", 4096, 0x4D, 0x72) == 0x90004D72
assert encode_ioctl_number("", 0, 0x4D, 0x71) == 0x00004D71
```

## 两个真踩过的坑

### 坑一：`4096 << 16` 落在 bit28

`4096 = 2^12`，`12 + 16 = 28`。所以 `4096 << 16 = 0x10000000`，不是
`0x00001000`。这个数字看着无害，但如果把它和"已移位的方向常量"
`1<<30` 相加，得到 `0x50000000` ——

```
  0x40000000   (以为的 _IOC_WRITE)
+ 0x10000000   (4096<<16，实际落在 bit28)
= 0x50000000   ← 方向段读出 1|1 = WRITE|READ
```

它不报错、不崩。表现是参数永远送不进去，也没有错误码。

**修法**：常量只存段内取值（0/1/2/3），位移只在 `encode_ioctl_number` 里
做一次；并且断言 `size <= 0x3FFF`，因为 `16384 = 2^14`，`14 + 16 = 30`
会直接踩进方向段。

### 坑二：heredoc 重定向头写两遍

生成工具脚本时，`build_heredoc` 输出 `cat <<'TAG'` + 正文 + `TAG`，
调用方又写一遍：

```bash
__CATAMOUNT_HELP="$(cat <<'CATAMOUNT_HELP_EOF'
cat <<'CATAMOUNT_HELP_EOF'      ← 第二遍，被当成正文
...
```

结果 `bash` 把第二行当命令执行，报 `CATAMOUNT_HELP_EOF: command not found`。

**修法**：`build_heredoc` 只输出正文 + 结束 tag（末尾不回行），
调用方负责拼 `$(cat <<'TAG'` 和 `)"`。

## RUN 的状态码

| 码 | 名字 | 语义 |
|---|---|---|
| 1 | `json_ok` | payload 是合法 JSON，调用方解析 |
| 2 | `tool_error` | 工具或 RPC 错误，payload 是 JSON 诊断 |
| 3 | `verbatim_text` | payload 是纯文本，**原样打印，不解析** |
| 0 | `legacy` | 老 daemon，状态在结果 JSON 的字段里 |

**1 和 3 为什么必须分开**：工具返回 `"hello"`（带引号的字符串）时，
它到底是"一段文本 hello"还是"一个 JSON 字符串值 hello"？只看 payload
没法区分。所以必须由状态码来定。

## 内核替身

```bash
python -m catamount abi simulate --bytes 1,4092,4093,8192
```

`KernelSimulator` 做的事：一次只接 4096 字节、RUN 时才封参、NEXT 返回
一帧、空帧表 EOF、5 秒超时开始取消。这样 `1B / 4092B / 4093B / 8MiB`
这些边界可以被穷举，而不需要 root 挂真 FUSE。

MAX_ARGS 是 8 MiB。超了直接 `EABI`，不做半截解析——因为"参数被截断"
比"参数被拒绝"危险得多。
