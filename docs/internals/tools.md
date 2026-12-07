# 实现笔记：`catamount/tools/`

## 职责

把「调用一个工具」编译成一段可执行脚本。纯函数，同输入永远同输出。

## 关键文件

| 文件 | 内容 |
|---|---|
| `argv.py` | argv 序列化/反序列化，含特殊字符转义 |
| `help.py` | tool schema → 人可读 help 文本 |
| `compiler.py` | `(tool_path, argv)` → bash heredoc 脚本 |
| `jobs.py` | 作业调度（简单的 FIFO，不带并发） |

## 数据流

```
compile(tool_path, argv)
  → args_str = argv.serialize(argv)       # 每个参数单独 quote
  → body = f"python -m catamount exec --tool {tool_path} <<'EOF'\n{args_str}\nEOF"
  → script = "#!/usr/bin/env bash\nset -euo pipefail\n" + body
```

## 不变量

1. **纯函数**：同样的输入必须产出字节级相同的脚本。这保证导出的 digest 稳定。
2. **`set -euo pipefail`**：任何一步失败立刻退出，不吞错误。
3. **heredoc 用 `<<'EOF'`（单引号）**：不做变量展开。否则参数里的 `$HOME`
   会被 shell 展开，语义就变了。
4. **help 不超过 `help_max_bytes`（默认 4096）**：超过截断并加标记。
5. **argv 每项独立 quote**：不能简单用空格连接，参数里可能有空格。

## 踩过的坑

**`<<EOF` vs `<<'EOF'`**

用不带引号的 `<<EOF`，参数里的 `$` / 反引号会被 shell 解析。
用户传 `--query '$foo'` 就变成空字符串了。必须 `<<'EOF'`。

**heredoc 不要带重定向头**

`build_heredoc` 只产出 heredoc 主体，`> file` 这种重定向头是调用方加的。
混在一起会让 helper 不可复用。

**参数里的换行**

一个参数含换行符时，heredoc 会把它当行分隔，破坏结构。
所以 `argv.serialize` 先把参数做 base64 或者转义。现在的实现是转义
（`\n` → `\x0a`），可读性好一点。

**schema 里没有 `description` 的工具**

MCP 允许 tool 只有 name 没有 description。help 生成器要兜底，
不能 `KeyError`。用 name 当描述，加标记 `(no description)`。

## 接着读

`docs/api/tools.md`；
`prompts/tool-calling.md`（给 agent 的调用提示词）；
`recipes/06-huge-tool-args.md`（超大参数的边界）。
