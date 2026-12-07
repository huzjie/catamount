# tools — 工具脚本生成

## 职责

把 MCP tool 的 `inputSchema` 变成可执行的 Bash 脚本：参数解析、
help 渲染、JSON 编码、分帧发送。

## 关键符号

| 符号 | 作用 |
|---|---|
| `coerce_typed(value, decl_type)` | 按类型名转换（**类型名是字符串**） |
| `parse_argv(argv)` | `--k=v` / `--k v` 双形式 → dict（全字符串） |
| `decode_args(raw, schema)` | 按 schema 转类型 |
| `encode_args(arguments)` | dict → wire bytes（JSON） |
| `args_to_shell(arguments)` | dict → `['--k=v', ...]` |
| `help_text(name, desc, schema)` | 渲染 help |
| `build_heredoc(body)` | 正文 + 结束 tag（**不带重定向头**） |
| `compile_script(server, tool)` | 生成完整 Bash 脚本 |
| `JobTable` / `background_stream` | 后台作业 |

## 用法

```python
from catamount.tools.argv import coerce_typed, parse_argv, decode_args
from catamount.tools.compiler import compile_script

coerce_typed("30", "integer")     # 30
coerce_typed("007", "string")     # '007'（不走 int）
coerce_typed('["a","b"]', "array")  # ['a','b']

raw = parse_argv(["--url=https://x", "--timeout=30"])
# {'url': 'https://x', 'timeout': '30'}   ← 全字符串
typed = decode_args(raw, SCHEMA)
# {'url': 'https://x', 'timeout': 30}

script = compile_script("docs", tool)   # 完整可执行 Bash
```

## 不变量

1. **`coerce_typed` 第二参是类型名字符串**，不是 schema dict。
   `coerce_typed(v, {"type": "integer"})` 不会转换，会原样返回。
2. **所有字段转换器统一签名**。不能用 `str` 当转换器（`str(x, enc)`
   语义冲突，会 TypeError）。
3. **`build_heredoc` 不输出重定向头**。调用方拼 `$(cat <<'TAG'`。
   两边都写一遍 = `command not found`。
4. **heredoc tag 必须带引号**（`'CATAMOUNT_HELP_EOF'`），否则 `$` 和
   反引号会被展开——参数里的 `$(rm -rf /)` 会被执行。
5. **`parse_argv` 阶段全是字符串**，类型转换在 `decode_args`。

## 什么时候别用它

- 不要用它处理非 Bash 环境（Windows 原生 cmd / PowerShell）。
- 不要把 help 文本直接 `echo`——必须走带引号 tag 的 heredoc。
- 不要在脚本里解析复杂嵌套 schema。深层 oneOf/anyOf 不支持。
