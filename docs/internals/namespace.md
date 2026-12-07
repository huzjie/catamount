# 实现笔记：`catamount/namespace/`

## 职责

把 MCP 的 URI 空间单射地映射到 POSIX 路径空间，再映射回来。所有上层模块都依赖这个映射是**可逆的**。

## 关键文件

| 文件 | 内容 |
|---|---|
| `codec.py` | 五类转义规则 + `encode_component` / `decode_component` |
| `layout.py` | URI 分类（`tools` / `resources` / `skills` / `servers`）+ 路径布局决策 |
| `__init__.py` | 对外只暴露 `encode_uri` / `encode_component` / `Layout` |

## 数据流

```
URI                 segments        components        path
mcp://demo/a/b  →   [a, b]      →   [a, b]        →   /demo/a/b
mcp://demo/../x →   [.., x]     →   [%2E%2E, x]   →   /demo/%2E%2E/x
mcp://demo/a/   →   [a, ]       →   [a, ~empty]   →   /demo/a/~empty
```

反向必须严格逆运算。`decode(encode(x)) == x` 对任意输入成立，这是单测里第一个断言。

## 不变量

1. **单射**：不同 URI 必须得到不同路径。做不到就无法用路径反查 URI。
2. **只含 ASCII 可打印字符**：输出集是 `[A-Za-z0-9._~%-]`。任何非 ASCII 字节一律百分号编码。
3. **幂等**：`encode(encode(x))` 不合法（因为 `%` 会被再编码），但 `decode(encode(x)) == x` 必须成立。
4. **可逆**：编码后能唯一还原，包括空段、点段、非层级段。

## 踩过的坑

**mojibake（真发生过）**

```python
elif b >= 0x80:
    out.append(chr(b))        # 错！把 UTF-8 字节当码点
```

`"日本語"` 编码成 UTF-8 是 9 个字节 `e6 97 a5 e6 9c ac e8 aa 9e`。
`chr(0xe6)` 得到 `'æ'`，于是路径变成 `'æ\x97¥æ\x9c¬èª\x9e'`——乱码。
正确做法是 `_pct(b)`，输出 `%E6%97%A5%E6%9C%AC%E8%AA%9E`。

**点段的两种处理**

URI 里的 `..` 是合法段（不是「上一级」的语义），必须编码成 `%2E%2E`。
如果用原文 `..`，内核在路径解析时会把它当「上一级」，路径穿越了。

**空段与尾部斜杠**

`mcp://demo/a/` 和 `mcp://demo/a` 是两个不同的 URI（前者有尾随空段）。
编码成 `/demo/a/~empty` 和 `/demo/a`——`~empty` 是专门的标记。
不加这个的话 `a//b` 和 `a/b` 会撞成同一个路径。

**父子冲突**

一个 URI 既是文件又是目录（`mcp://demo/x` 是 resource，`mcp://demo/x/y` 也是）
在文件系统里不可能。解法：值侧加 `~value` 后缀。

## 接着读

`docs/api/namespace.md` 有完整的转义规则表；
`adr/0002-namespace-encoding.md` 是编码方案的设计记录；
`configs/nasty-names.yaml` 是一组专门用来打碎编码的 URI。
