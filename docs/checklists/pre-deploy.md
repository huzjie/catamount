# 上线前检查单

逐条打勾，全勾完才算能上生产。

## 配置

- [ ] `config.yaml` 里每个 `servers[].name` 唯一（重名会让日志无法归因）
- [ ] `mcp.skip_failed_servers: true`（不要设 false，一台挂掉整个挂载会不可用）
- [ ] `catalog.max_nodes` 不超过 1,000,000（超了配置校验会拒）
- [ ] `catalog.max_bytes` 不超过 256 MiB
- [ ] `vfs.mountpoint` 目录已预先 `mkdir -p`（catamount 不帮你建）
- [ ] `obs.events_path` 的目录存在且可写，磁盘有空间轮转
- [ ] `obs.buffer_size` 是有界值，不是 0 或极大值
- [ ] `obs.capture_payload` 是 `false`（除非你明确知道需要记录内容）

## 自检

- [ ] `python -m catamount --config <cfg> doctor` 全绿
- [ ] `python -m catamount --config <cfg> config --validate` 报 OK
- [ ] `catalog --stats` 的 `nodes` 在预算的 80% 以下（留增长余量）
- [ ] `catalog --stats` 的 `skipped_servers` 为空
- [ ] `catalog --stats --json | jq .digest` 记下来（上线后比对用）
- [ ] 生产配置和测试配置的 `digest` 不同是**正常的**，别当问题

## 只读语义

- [ ] 四个写入口验证过全返回 `EROFS`(30)
- [ ] 上层代码捕了 `OSError` 且检查 `errno`，不是只捕 `PermissionError`
- [ ] agent 的提示词里写明了「写操作返回 EROFS 是设计不是故障」
- [ ] agent 的提示词里写明了碰撞前缀规则（如果有重名工具）

## 可观测

- [ ] `skipped_servers` 非空会告警
- [ ] `BudgetExceeded` 会告警
- [ ] 构建耗时超过阈值会告警
- [ ] 事件流有轮转策略（按天 + gzip 归档）
- [ ] 知道怎么查「谁读了哪个路径」（`obs query`）

## 资源

- [ ] 内存预留：`nodes × 2KB × 10` 粗估（10 万节点约 2GB）
- [ ] 磁盘预留：事件流每天约 `读次数 × 200B`
- [ ] CPU：构建是单线程的，别指望多核

## 回滚

- [ ] 旧版本的配置留了一份（字段改名的话要能迁回去）
- [ ] 知道怎么删快照重建（`rm` 快照文件即可）
- [ ] `docs/migration.md` 的对应章节读过

## 相关

`docs/ops/` 里每本手册对应上面某一项出问题时的处置流程。
上线不是终点，是这些手册开始有用的时候。
