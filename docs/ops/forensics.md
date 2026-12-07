# 运维手册：事后取证

> 适用场景：出了安全事故/审计要求，要回答「谁在什么时候读了什么」

## 典型症状

catamount 的 obs 层是全量事件流，但**默认不记录 payload 内容**
（只记 uri、node_id、字节数、耗时、pid）。理由：payload 可能含敏感数据，
全落盘等于开了个后门。

所以取证能回答的：谁、何时、读了哪个路径、读了多少字节。
不能回答的：读到的具体内容（除非你开了 `obs.capture_payload`）。


## 处置步骤

**第一步：拿到事件流**

```bash
ls -lh /var/log/catamount/events.jsonl*
```

默认按天切、gzip 归档。

**第二步：按时间窗筛**

```bash
python -m catamount obs query \
  --from 2026-12-07T00:00:00 --to 2026-12-07T23:59:59 \
  --event read --format table
```

**第三步：按 node id 追一条链**

一个 node id 的生命周期（分配 → 被读 N 次 → 快照失效）在事件流里是完整的。

```bash
python -m catamount obs trace --node-id 16
```

**第四步：重放**

如果你有会话记录（`--session` 开的），可以完整重放一遍：

```bash
python -m catamount replay --session /var/log/catamount/sessions/sess-abc.jsonl --verify-digest
```

`--verify-digest` 会比对重放后的快照 digest 跟当初记录的是否一致——
一致就证明「现在读到的跟当初读到的完全一样」，这是取证时最有力的一句话。


## 命令

```bash
# 一天的全部读操作
python -m catamount obs query --from 2026-12-07T00:00:00 --to 2026-12-08T00:00:00 --event read --format table

# 谁读得最多
python -m catamount obs query --event read --group-by pid --agg count --order desc --limit 20

# 敏感路径
python -m catamount obs query --uri-prefix 'mcp://demo/resources/secrets' --format table

# 单节点全生命周期
python -m catamount obs trace --node-id 16

# 重放校验
python -m catamount replay --session /var/log/catamount/sessions/sess-abc.jsonl --verify-digest

```

## 回滚 / 兜底

取证不需要回滚。但要注意：**事件流本身也是证据，别在调查期间让它被轮转删掉**。
先把 `/var/log/catamount/` 整个打成 tar 存到别处，再开始查。

