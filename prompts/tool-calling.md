# 工具调用规范

给"要连续调 10 个工具"的任务。

---

## 返回值约定

| 返回码 | 含义 | 你该做什么 |
|---|---|---|
| 0 | 成功 | — |
| 1 | 成功，输出是 JSON | 按 JSON 处理 |
| 2 | 工具报错 | 读 stderr（是 JSON 诊断），**不要立刻重试** |
| 3 | 成功，输出是纯文本 | 原样读，**不要当 JSON 解析** |

**3 不要当 JSON**：工具返回 `"hello"`（带引号）时，它可能真的想返回
一个带引号的字符串，也可能是文本里正好有引号。状态码告诉你答案。

## 报错怎么处理

`status 2` 时的 stderr 是 JSON，形如：

```json
{"error": "invalid_argument", "field": "url", "hint": "需要 http:// 或 https:// 前缀"}
```

**先读 hint，再决定重试。** 常见三类：

1. `invalid_argument` → 参数错，改参数重试（便宜）
2. `upstream_error` → 上游错，等一会儿重试（可能有用）
3. `not_supported` → 这个工具不支持这个操作，**换工具**（别重试）

重试同一组参数 3 次是浪费时间。第 2 次还失败就该换路径。

## 长输出

```bash
./tools/big_output --json | head -c 4000     # 先看前 4 KB 的结构
./tools/big_output --json | jq '.items | length'
```

不要一次性把 5 MB 的输出全读进上下文。

## 大参数

参数上限 8 MiB。更大的要写文件：

```bash
./tools/process --input=/tmp/huge.json     # 假设工具支持文件输入
```

如果工具只接受内联参数，那它就是不适合大输入的工具——换一个。

## 串行 vs 并行

有依赖就串行（后一个的参数来自前一个的输出）。
无依赖就并行：

```bash
./tools/a --x=1 > /tmp/a.out &
./tools/b --y=2 > /tmp/b.out &
wait
```

catamount 的 `--background` 也是这个用途。

## 不要在循环里重复看 --help

```bash
# 错的
for f in a b c; do ./tools/$f --help; ./tools/$f --go; done

# 对的
./tools/a --help; ./tools/b --help; ./tools/c --help
for f in a b c; do ./tools/$f --go; done
```

省一半调用。
