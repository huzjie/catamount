# 工具脚本

## 样子

挂载后每个 tool 是一个可执行文件：

```bash
$ ls tools/
fetch_page  list_api_endpoints  search_docs

$ ./tools/fetch_page --help
fetch_page — 抓取一个网页并返回正文
用法: fetch_page --url=URL [--timeout=30]
参数:
  url      (string, 必填)  目标 URL
  timeout  (integer, 可选) 超时秒数，默认 30
```

`--help` 的文本是从 MCP 的 `inputSchema` 渲染的，不是手写的。

## 参数编解码

`tools/argv.py` 负责三层转换：

```
shell argv  →  ["--url=https://x", "--timeout=30"]
typed       →  {"url": "https://x", "timeout": 30}    ← 按 schema 转类型
wire        →  json.dumps(...).encode()
```

反方向也一样。类型转换用的是 `coerce_typed`：

```python
coerce_typed("30", {"type": "integer"})   # → 30
coerce_typed("true", {"type": "boolean"}) # → True
coerce_typed("a,b", {"type": "array", "items": {"type": "string"}})
# → ["a", "b"]
```

`string` 之所以不能直接当转换器用，是因为 `str(x, encoding)` 的语义冲突——
`str(b"abc", "utf-8")` 是解码，`str("abc", "utf-8")` 是 TypeError。所以
所有字段转换器统一签名 `(key, value, origin)`，用一个 `_as_str`。

## heredoc 防注入

帮助文本要嵌进 Bash 脚本。如果直接用 `echo "$HELP"`，参数里的
`$(rm -rf /)` 会被执行。

正确做法是带引号 tag 的 heredoc：

```bash
__CATAMOUNT_HELP="$(cat <<'CATAMOUNT_HELP_EOF'
...任意内容，$ 和 ` 都不展开...
CATAMOUNT_HELP_EOF
)"
```

`'CATAMOUNT_HELP_EOF'` 的引号是关键。没有引号，heredoc 会做变量展开
和命令替换。

验证：

```bash
python -m catamount eval --suite runtime
# 或直接测：
./tools/fetch_page --url='$(touch /tmp/PWNED)'
ls /tmp/PWNED   # 不应该存在
```

## 输出整形

`exec/jsonout.py` 按 shape 决定怎么打：

| shape | 输出 |
|---|---|
| `text` | 原样打印（status 3） |
| `json` | 2 空格缩进 JSON |
| `table` | 取 list[dict] 渲染成对齐表格 |

```bash
python -m catamount tool-run --config config.yaml fetch_page --url=https://example.com
# 直接打印正文（text）

python -m catamount tool-run --config config.yaml list_api_endpoints --json
# 缩进 JSON
```

## 后台作业

`tools/jobs.py` 支持把长调用扔到后台：

```bash
python -m catamount tool-run --config config.yaml fetch_page \
  --url=https://slow.example.com --background
# job 7a3f started (pid 12345)
# 用 python -m catamount stats 看进度
```

超过 8 MiB 的参数会被拒（`EABI`），不做截断。理由：截断的参数会让工具
拿到半截输入，可能产生更坏的结果（比如写文件写到一半）。

## 编译器

`tools/compiler.py` 生成完整脚本。结构：

```bash
#!/bin/bash
set -euo pipefail
# 1. help 文本（heredoc）
# 2. --help 处理
# 3. 参数解析（case 循环）
# 4. JSON 编码
# 5. 分帧 write
# 6. ioctl RUN
# 7. ioctl NEXT 循环
# 8. 按 status 分发输出
```

每一段都可单独测。`doctor` 的 `tool script` 项检查 shebang 和
heredoc tag 的引号。
