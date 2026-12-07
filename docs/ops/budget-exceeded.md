# 运维手册：预算超限打断 catalog 构建

> 适用场景：构建到一半抛 `BudgetExceeded`，快照不完整

## 典型症状

```
catamount.errors.BudgetExceeded: catalog build halted: nodes 262144 > max_nodes 262144
```

或者：

```
catamount.errors.BudgetExceeded: catalog build halted: bytes 67108864 > max_bytes 67108864
```

注意**是在超限的那一刻停**，不是超完了才报警。所以你会拿到一个
「刚好卡在边界上」的部分快照。这是刻意的：宁可给你不完整但确定的数据，
也不要让你以为拿到了全量。

两种预算：
- `max_nodes`：节点数上限。**父目录也计一次**，所以实际会比「文件数」大
- `max_bytes`：payload 字节上限（只算内容，不算路径字符串）


## 处置步骤

**先分清是「该调预算」还是「上游太大」。**

看 `catalog --stats` 的输出：

```
nodes: 262144 / 262144  (100.0% used)
bytes: 41943040 / 67108864  (62.5% used)
depth_max: 9
halted_at: mcp://demo/tools
```

- bytes 还有余量但 nodes 满了 → 上游节点确实多，调 `max_nodes`
- 两者都在涨但**不收敛** → 上游有环（同一个 URI 被反复发现），先查上游
- `halted_at` 落在某个具体 server → 那台服务器的工具列表异常膨胀

**调预算的位置**：`config.yaml` 的 `catalog.max_nodes` / `catalog.max_bytes`。
硬上限 1000000 节点 / 256 MiB，超过会被配置校验拒掉（防止有人填个大数把内存打爆）。

**真需要海量节点怎么办**：别调预算，用**分片挂载**。每个 MCP server 挂一个独立的
catamount 实例，各自有预算，agent 按需挂载其中几个。这是 `configs/named-mount.yaml`
示范的路径。


## 命令

```bash
# 看当前用量
python -m catamount --config configs/default.yaml catalog --stats

# 压测：换更大的预算看收敛点
python -m catamount --config configs/large-budget.yaml catalog --stats

# 紧预算：验证超限行为是否符合预期
python -m catamount --config configs/tight-budget.yaml catalog --stats || echo "如期超限"

# 分片挂载（每个 server 一个挂载点）
python -m catamount --config configs/named-mount.yaml mount --mountpoint /mnt/cm-shard

```

## 回滚 / 兜底

改成 `configs/default.yaml` 的默认预算（262144 / 64 MiB）重来。
预算只影响构建，不影响上游 MCP 服务器——它们完全不知道发生了什么，
所以回滚零成本。

