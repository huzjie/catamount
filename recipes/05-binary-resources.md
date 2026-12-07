
# 配方 05：资源是图片 / zip 等二进制

## 场景

MCP 资源不一定是文本。可能是 `image/png`、`application/zip`、
`application/octet-stream`。

## 配置

```yaml
catalog:
  max_bytes: 134217728        # 二进制会占更多，预算放宽一倍
skills:
  max_file_bytes: 4194304     # 技能文件上限也放宽
```

## 命令

```bash
# 先确认 mime 类型对不对
python -m catamount probe --config config.yaml --verbose

# 导出成真实文件，用 file 验
python -m catamount export --config config.yaml --out /tmp/tree
file /tmp/tree/resources/images/logo
```

## 期望输出

```
/tmp/tree/resources/images/logo: PNG image data, 256 x 256, 8-bit/color RGBA
```

## 为什么

这里有一个曾经的**数据损坏 bug**，值得单独讲：

帧协议原来用 `chunk.rstrip(b"\x00")` 在解码端去掉补零。于是：

```
b"abc\x00"  → 往返后变成 b"abc"     ← 少一个字节
b"\x00"     → 往返后变成 b""        ← 空文件
```

文本资源几乎不会以 `\x00` 结尾，所以一直没被发现。但 PNG 的尾部是
`IEND` + CRC，CRC 恰好可能是 `\x00` 结尾；zip 的尾部更像。

**修法**：每帧带 4 字节长度前缀。补零是 padding，不能靠"猜"区分。

```bash
python -m catamount eval --suite core   # abi_frame 覆盖这条
python examples/06_abi_frames.py        # 直接看往返结果
```

## 边界

- `cat` 一个二进制文件会把非 UTF-8 字节打成一堆乱码。用
  `python -m catamount export` 导出再 `file` 验。
- 大二进制会吃 `catalog.max_bytes` 预算。二进制多的服务器要放宽。
- `text` 与 `json` shape 的渲染只对文本有意义。二进制只能原样导出。
