
# 配方 06：参数超过 8 MiB

## 场景

某个工具要传一个 20 MB 的 JSON，或者一整份文档作为参数。

## 现状

`MAX_ARGS_BYTES = 8 MiB` 是硬上限。超了直接 `EABI`，**不做截断**。

```bash
python -m catamount tool-run --config config.yaml big_tool --input=@huge.json
# EABI: arguments exceed 8388608 bytes
# hint: 把大参数写进文件，用工具自己读；8 MiB 是硬上限
```

## 三种出路

### 出路一：改工具，让它读文件

大多数"要传大参数"的工具，其实可以改成收一个路径：

```yaml
# 改之前
properties:
  content: {type: string}     # 20 MB 塞进来

# 改之后
properties:
  path: {type: string}        # 传路径，工具自己读
```

这是**唯一正确的解法**。让工具读文件比让协议传 20 MB 好三个数量级。

### 出路二：分块调用

如果工具支持 append 语义：

```bash
./tools/append_doc --doc=report --chunk=1 < part1.txt
./tools/append_doc --doc=report --chunk=2 < part2.txt
./tools/append_doc --doc=report --finalize
```

### 出路三：换工具

如果原工具既不吃路径也不支持分块，说明它设计上就不适合大输入。
换一个，或者先在挂载点外面预处理（`jq` 筛出需要的字段再传）。

## 为什么不做截断

截断的参数会让工具拿到**半截输入**。半截 JSON 会解析失败（还算好），
半截文档会被写进去（更坏），半截 SQL 可能被执行（最坏）。

"拒绝"是明确的信号；"截断"是一个看起来成功、实际错误的结果。

## 边界

- 8 MiB 是**累积**上限，16 次 APPEND 各 512 KB 也超。
- 超限发生在 `APPEND` 阶段，不是 `RUN` 阶段——所以工具根本不会被调用。
- 如果确实需要更大，改 `tools.max_args_bytes`。但先想清楚：一个需要
  100 MB 参数的工具，是不是应该改成文件协议？
