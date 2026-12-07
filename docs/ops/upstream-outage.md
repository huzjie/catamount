# 运维手册：上游 MCP server 整个不可达

> 适用场景：启动时某台 server 连不上，或者跑着跑着它挂了

## 典型症状

catamount **不会因为一台 server 挂了就整体失败**。行为是：

- 启动时不可达 → 跳过，在 `skipped_servers` 记一笔，其余照常构建
- 运行中挂了 → 已缓存的节点继续可读（快照是冻结的），`refresh` 会失败但这不影响读

这意味着**故障是静默降级的**。好的一面是不雪崩，坏的一面是你可能压根不知道
有一台 server 掉了——除非你看 `catalog --stats`。


## 处置步骤

**第一步：让降级可见**

监控 `skipped_servers` 的数量。非 0 就报警。catamount 的 obs 事件流里
每次跳过都会发一条 `server_skipped` 事件。

**第二步：区分「暂时不可达」和「配置错了」**

```
skipped_servers:
  - name: demo
    reason: FileNotFoundError('npx: command not found')
  - name: audit
    reason: TimeoutError('handshake after 10000ms')
```

第一种是配置/环境问题（永远修不好，要靠重试），第二种可能自愈。

**第三步：熔断**

不要在 `refresh` 里无限重试不可达的 server。配置：

```yaml
mcp:
  skip_failed_servers: true
  failed_server_cooldown_ms: 60000   # 一分钟内不再尝试
```

**第四步：如果只有一台 server 而它挂了**

那就是全空快照——根目录能 `readdir` 但只有一个 `.` 和 `..`。
`doctor` 会在 `mount end-to-end` 那一项报「根只有 2 条」，这是**正确行为**
不是 bug。


## 命令

```bash
# 看跳过了哪些
python -m catamount --config configs/default.yaml catalog --stats | grep -A5 skipped

# 单独测一台 server 的连通性
python -m catamount --config configs/default.yaml doctor --server demo

# 用 stdio filesystem server 验证 transport 通路（不依赖网络）
python examples/02_stdio_filesystem.py

# 模拟上游全挂
python -m catamount --config configs/resources-only.yaml doctor

```

## 回滚 / 兜底

`skip_failed_servers` 保持 `true`（默认）。**不要**改成 `false`——
那会让一台 server 的故障升级成整个挂载不可用，这是更糟的故障模式。

如果业务上必须保证完整性，那就在外层做健康检查，别改 catamount 的降级策略。

