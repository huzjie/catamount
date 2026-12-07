# 故障响应检查单

出事了按顺序走，别凭记忆。

## 第一分钟：别动手

- [ ] **先保证据**：`tar czf /tmp/cm-evidence-$(date +%s).tgz /var/log/catamount/`
- [ ] 别重启。重启会丢掉进程内存里的快照和 handle 状态
- [ ] 别改配置。现在改的东西会污染判断

## 第二分钟：定性

问三个问题：

- [ ] **是「读不到」还是「读到错的」？**
  - 读不到 → 大概率上游 / 预算 / 挂载
  - 读到错的 → 严重，可能是编码或帧解码 bug，立刻停用
- [ ] **影响面**：一个进程 / 一台机器 / 全部？
- [ ] **什么时候开始的**：看一下最后一条正常事件的 `ts`

## 第三分钟：跑 doctor

```bash
python -m catamount --config <cfg> doctor
```

- [ ] 有 FAIL → 按 FAIL 那一项的手册走（`docs/ops/`）
- [ ] 全绿 → 加 `catalog --stats`：

```bash
python -m catamount --config <cfg> catalog --stats
```

- [ ] `skipped_servers` 非空 → `docs/ops/upstream-outage.md`
- [ ] `halted_at` 非空 → `docs/ops/budget-exceeded.md`
- [ ] 两者都空 → 继续往下

## 第四分钟：看事件流

```bash
# 最近 5 分钟
python -m catamount obs query \
  --from $(date -u -d '5 min ago' +%FT%TZ) --format table | tail -50
```

- [ ] 有没有 `error` 事件？`errno` 是多少？
- [ ] 有没有大量 `read` 同一个 node（可能是 agent 循环）？
- [ ] 有没有 `refresh` 风暴（短时间内几十次）？

## 第五分钟：定位后行动

| 定位结果 | 动作 |
|---|---|
| 上游 server 挂了 | 摘掉它，重启挂载（降级可用） |
| 预算超限 | 调预算或分片，见对应手册 |
| 单节点反复读 | 大概率 agent 逻辑问题，不是 catamount |
| 文件系统 EIO | **立刻停用并保留现场**，这是 bug |
| 读到错误内容 | **立刻停用并保留现场**，这是数据完整性 bug |

## 恢复后

- [ ] 记录：什么时间、什么症状、根因、怎么修的
- [ ] 如果根因是「配置错了」→ 加到 `docs/checklists/pre-deploy.md`
- [ ] 如果根因是「代码 bug」→ 加一条 eval 用例，防止回归
- [ ] 如果根因是「文档没说清」→ 改文档
- [ ] 检查告警是否**该响没响**——没响说明监控有洞

## 一条经验

**「读到错的」永远比「读不到」严重。** 读不到是可用性问题，
读到错的是正确性问题，而正确性问题会一路传播到下游决策。
遇到后者，先停用再排查，不要边跑边查。
