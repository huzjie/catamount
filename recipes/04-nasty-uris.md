
# 配方 04：URI 里有 `..` / 空段 / 非层级

## 场景

MCP 的 URI 允许 `..` 当普通段、允许空段、允许 `foo:bar` 这种非层级形状。
直接拼路径会同时撞上"逃逸"和"静默覆盖"。

## 配置

```yaml
# configs/nasty-names.yaml
server:
  - name: nasty
    transport: memory
    fixture: nasty
```

## 命令

```bash
python -m catamount ls --config configs/nasty-names.yaml resources
python -m catamount eval --suite naming
```

## 期望输出

```
✅ nasty_names   8 个文件，无越界段，含 ~empty 与 %2E%2E
```

## 映射表

| 原始 | 编码后 | 为什么 |
|---|---|---|
| `..` | `%2E%2E` | POSIX 会把 `..` 解析成父目录 |
| `.` | `%2E` | 同上 |
| 空段 | `~empty` | 否则 `a//b` 的 `//` 被吞 |
| `foo:bar` | `~opaque/~~sha256-…` | 非层级，没有路径结构 |
| `a~empty` | `a%7Eempty` | `~` 是保留字符 |
| 250 字符 | `~~sha256-<digest>` | 超过文件名上限 |
| 文件 `a/b` + 目录 `a/b/` | 目录变 `b~value` | POSIX 不允许同名 |

## 为什么

判据只有两条，必须是**自动化**的：

```python
segs = encode_uri(uri)
assert all(s not in (".", "..") for s in segs)   # 不逃逸
assert [decode_component(s) for s in segs]       # 可逆
```

靠 review 是不够的——`%2E%2E` 和 `..` 长得不像，但内核只认后者。
写一条容易，写全很烦，所以必须机器验。

## 边界

- **`~` 在用户数据里必须转义**。不转的话 `a~empty` 会和"空段"标记混。
- **不能"过滤"掉危险字符**。过滤会让两个不同 URI 撞成同一个路径，
  是静默数据丢失。必须转义。
- **digest 命名不可逆**。`~~sha256-…` 还原不出原文，调用方要查
  catalog 的 reverse map。这是"超长名"的代价，无法避免。
