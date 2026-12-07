# 命名空间：URI → POSIX 路径

## 问题

MCP 的 URI 空间比 POSIX 路径**大**：

- `..` 可以是一个普通段（`file:///a/../b` 里的 `..` 是名字的一部分）
- 空段合法（`file:///a//b`）
- 可以带 scheme（`foo:bar`、`urn:isbn:123`）
- 层级可以无限深
- 同一个服务器里允许只差大小写的两个 URI

直接拼成路径会同时撞上"逃逸"和"覆盖"两类问题。后者更坏：静默覆盖。

## 编码规则

| 输入特征 | 编码 | 例子 |
|---|---|---|
| 段是 `.` 或 `..` | 点转义 | `..` → `%2E%2E` |
| 段是空 | 空段标记 | `` → `~empty` |
| URI 非层级（无 `//`） | opaque 标记 | `foo:bar` → `~opaque-foo%3Abar` |
| 段尾有特殊后缀冲突 | 后缀标记 | `x~empty` → `x~suffix~empty` |
| 父子同名（file 与 dir） | 值标记 | `a/b` 文件与 `a/b/` 目录 → `b~value` |
| 名字超长 | digest 后缀 | `…<128字符>` → `…-<digest8>` |

`~` 开头的段是保留的，用户数据里的 `~` 必须被转义，否则会与以上标记混。

## 判据

只有两条硬判据，其余都是美学：

```python
from catamount.namespace.codec import encode_uri, decode_component

for uri in all_uris:
    path = encode_uri(uri)
    # 1. 可逆
    assert decode_uri(path) == uri
    # 2. 不逃逸
    assert all(seg not in (".", "..") for seg in path.split("/"))
```

`eval --suite naming` 就是跑这两条，fixture 里有 8 条恶心名字。

## 跨服务器同名

两个服务器都有 `search` 工具时：

```
tools/alpha:search     ← 都加前缀
tools/beta:search
tools/fetch_page       ← 服务器内唯一的名字保持原样
```

关键：**两侧都加前缀，不能只给后挂的加**。只给后挂的加前缀意味着
"先挂的服务器抢到了裸名字"，于是挂载顺序变了导出结果就变了——这是
一个非常难查的不确定性。

```bash
# 验证
python -m catamount eval --suite naming
# ✅ collision  tools = ['alpha:search','beta:search','fetch_page',...]
```

## 为什么不用 hash 全量命名

一个诱人的做法是"所有路径都用 `sha256(uri)[:16]`"。它解决冲突，
但彻底破坏了可读性——`ls tools/` 出来一堆十六进制，agent 没法靠名字
猜语义，整个项目的价值就没了。

所以 catamount 只在**必须**时才用 digest（超长名），其余保持可读。

## `~value` 这条规则从哪来

catalog 里可能同时存在"文件 `a/b`"和"目录 `a/b`"。POSIX 不允许同名。
但如果把其中一个改名，agent 的直觉（"`a/b` 是一个东西"）就断了。

`~value` 的做法：文件保留 `b`，目录变成 `b~value/`。这样 `cat a/b`
仍然拿到文件，`ls a/b~value/` 拿到目录内容。两个都能访问，只是
目录多了个后缀提示"这里有父子冲突"。

## 保留名

`data/reserved.py` 里的保留名不允许出现在用户数据里：

```
~empty  ~opaque  ~suffix  ~value  ~server-
```

`~server-` 是挂载根下给 named mount 用的前缀（`named: true` 时根变成
`~server-docs/` 这样的形状）。
