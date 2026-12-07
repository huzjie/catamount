# 实现笔记：`catamount/obs/`

## 职责

记录「谁在什么时候读了什么」，但不记内容。为运行时可观测性和事后取证服务。

## 关键文件

| 文件 | 内容 |
|---|---|
| `events.py` | 事件数据结构 + 环形缓冲 |
| `sinks.py` | 文件 sink（JSON Lines）+ 内存 sink（测试用） |
| `query.py` | `obs query` 的时间窗 / 事件类型 / 分组聚合 |

## 数据流

```
read(fd, n)
  → sink.emit({"ts": now_iso(), "event": "read", "node_id": ..., "bytes": n, ...})
  → 环形缓冲满则丢最旧的一条（并记一条 dropped 事件）
  → 文件 sink 异步 flush（每 1s 或每 100 条）
```

## 不变量

1. **默认不记 payload**。只有 `obs.capture_payload: true` 才记。
   理由：payload 可能含敏感数据，全落盘等于开了个后门。
2. **缓冲必须有界**。无界缓冲是真泄漏。
3. **时间戳用 ISO 8601 带时区**。`2026-12-07T10:23:45.123+08:00`。
4. **事件流是 append-only 的 JSON Lines**。一行一个事件，便于 `grep` 和 `jq`。

## 踩过的坑

**时间戳只能在 obs 层出现**

catalog 的节点里绝对不能有时间戳（会破坏 digest）。所以时间信息全部
集中在 obs 层，且 obs 层的内容不参与 digest 计算。

**环形缓冲的丢弃要记账**

缓冲满时丢最旧的一条，同时发一条 `event: "dropped"` 记录丢了多少条。
不记账的话你会以为「这段时间没读操作」，其实是没记下来。

**`group-by` 的实现**

`obs query --group-by pid --agg count` 需要把全部事件过一遍。
如果事件流有 100 万行，这会慢。加 `--from` / `--to` 时间窗是必须的，
没有时间窗的聚合查询在生产环境会超时。

## 接着读

`docs/ops/forensics.md`（取证流程）；
`adr/0009-obs-no-payload.md`（不记内容的决策）；
`schemas/event.schema.json`（事件结构）。
