# ADR 0006：open 时拷贝内容（快照语义）

- 状态：已采纳
- 日期：2026-12-01

## 背景

catalog 可以被 `refresh` 刷新（服务器 `listChanged` 通知、TTL 到期）。
如果在 `read` 时才去 catalog 取内容，一个 1 MB 文件读到 600 KB 时
服务器返回新版本，前后两半来自不同版本。

## 选项

**A. 每次 read 去 catalog 取**：总是最新。

**B. open 时拷贝一份**：快照。

**C. 版本号 + 读到版本变化就报错**：严格但麻烦。

## 决定

选 B。

## 理由

A 的问题是**数据损坏**，不是"不够新"。半个旧版本 + 半个新版本，
可能是一个语法合法的 JSON（但语义错了），也可能是一段合法的代码
（但逻辑错了）。这种错误极难在 agent 侧发现。

B 的代价是内存：每个打开的 handle 持有一份内容。但工具/资源文件通常
很小（fixture 里最大 1 MB，`skills.max_file_bytes` 上限 1 MiB），
且 handle 表在 `close` 后释放。

C 是对的但过度设计：绝大多数场景不需要"读到一半发现变了"的精细处理。

## 代价

1. **新内容要重新 open 才能看到**。`cat` 每次都 open，所以没问题；
   但如果脚本 `exec 3< tools/x` 然后一直读 fd 3，就一直是旧内容。
   这是 POSIX 的预期行为，不是 bug。
2. **内存占用与"同时打开的文件数 × 文件大小"成正比**。

## 怎么验证

```python
h = mount.open("tools/fetch_page")
body1 = mount.handle_read(h, 10)
mount.refresh()                      # 刷新 catalog
body2 = mount.handle_read(h, 10)     # 仍然是旧内容
assert body1 + body2 == original[:20]
```

`eval core` 的 `skill_hardlink` 顺带覆盖了 handle 的基本路径。
