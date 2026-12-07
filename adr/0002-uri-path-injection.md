# ADR 0002：URI → 路径必须是单射且不逃逸

- 状态：已采纳
- 日期：2026-12-01
- 依赖：ADR 0001

## 背景

MCP URI 不是"友好的相对路径"。它允许 `..` 当普通段、允许空段、
允许非层级 scheme、允许只差大小写的两个 URI 共存。

## 选项

**A. 全部 hash**：`sha256(uri)[:16]`。绝对无冲突。

**B. 段级转义 + 少数情况用 digest**：可读性优先，只在必要时退化。

**C. 直接拼**：`uri.split("://")[1]`。

## 决定

选 B。

## 理由

A 彻底破坏可读性。`ls tools/` 出来 40 个十六进制串，模型没法靠名字猜
语义——整个项目的价值就没了。这是最坏的一种"安全"：正确但没用。

C 显然不可行（逃逸 + 静默覆盖）。

B 的规则表（见 `docs/namespace.md`）覆盖六类边界，只在"名字超长"
这一种情况下用 digest。实测 200 个资源的 fixture 里，0 个触发 digest。

## 代价

1. **规则表要穷举对**。少一条就是一次静默覆盖。
2. **`~` 变成保留字符**。用户数据里的 `~` 必须被转义，多一层。
3. **需要两条硬判据的自动化测试**，不能靠 review。

## 怎么验证

```python
for uri in all_uris:
    path = encode_uri(uri)
    assert decode_uri(path) == uri                          # 可逆
    assert all(seg not in (".", "..") for seg in path.split("/"))   # 不逃逸
```

`eval --suite naming` 跑这个，fixture 是 8 条恶心名字：
`..`、``、`a//b`、`foo:bar`、大小写对、128 字符、`~empty` 字面量、`%2E..`。
