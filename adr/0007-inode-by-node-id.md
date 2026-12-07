# ADR 0007：inode 按 node id 分配，实现硬链接语义

- 状态：已采纳
- 日期：2026-12-01
- 依赖：ADR 0001

## 背景

一个 MCP skill 会同时出现在两个位置：
`skills/demo/SKILL.md`（作为技能目录）和
`resources/skill/demo/SKILL.md`（作为 resource 暴露）。

## 选项

**A. 按路径分配 inode**：两个路径两个 inode，`nlink == 1`。

**B. 按 node id 分配**：同一个 node 同一个 inode，`nlink == 2`。

**C. 只保留一个路径**：在 `resources/` 下不暴露 skill。

## 决定

选 B。

## 理由

A 的问题是它**说谎**：同一个逻辑文件被报成两个不同的 inode。
`find . -samefile` 失效，`stat` 的 `nlink` 是 1（但实际上是两处引用）。
agent 如果靠 inode 去重，会重复处理同一份内容。

C 会破坏 `resources/skill/` 这个约定俗成的路径——很多 skill 加载器
就去那里找。

B 的正确性来自 catalog 本身：两个路径对应的是同一个 `Node` 对象。
inode 表以 node id 为键，自然就共享了。这不是"额外实现硬链接"，
而是"不主动破坏它"。

## 代价

1. **inode 号不连续**。用 node id 当 inode，所以数字会跳。无所谓。
2. **需要 node id 在 catalog 内唯一**。catalog 构建时按 `(server, kind, name/uri)`
   派生 id，有测试覆盖。

## 怎么验证

```bash
python -m catamount eval --suite core
# ✅ skill_hardlink   skills/demo/SKILL.md ino=16, resources/skill/... ino=16
```

两边 ino 必须是同一个数。
