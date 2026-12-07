# 运维手册索引

这套手册写给**把 catamount 部署出去之后要守着它的人**，不是写给第一次跑的开发者。
第一次跑看 `INTRO.md` 和 `docs/faq.md`；这里全是「线上出事了怎么办」。

| 手册 | 什么时候翻它 |
|---|---|
| [mount-fails.md](mount-fails.md) | 挂载点建不出来 / 建出来是空的 |
| [readonly-violations.md](readonly-violations.md) | 有进程想写，拿到 EROFS 而不是 EIO |
| [budget-exceeded.md](budget-exceeded.md) | `BudgetExceeded` 把 catalog 构建打断了 |
| [slow-catalog.md](slow-catalog.md) | 构建慢得超出预算，refresh 卡住 |
| [naming-collision.md](naming-collision.md) | 两台服务器的工具重名，裸名不见了 |
| [transport-hang.md](transport-hang.md) | 子进程不返回，整条链路挂死 |
| [memory-growth.md](memory-growth.md) | 常驻进程 RSS 一直涨 |
| [upstream-outage.md](upstream-outage.md) | MCP 服务器整个不可达 |
| [upgrade.md](upgrade.md) | 换版本，要保证快照还能读 |
| [forensics.md](forensics.md) | 事后取证：到底谁读了什么 |

## 一条铁律

**只读挂载永远不会因为内部错误返回 `EIO`。**
如果你在日志里看到 `EIO`，那不是 catamount 抛的——去看内核或 FUSE 层。
catamount 所有「不该发生」的分支都收敛到 `EROFS`，这是刻意的：让 agent 的
「试试看能不能写」探测得到确定答案，而不是随机失败。

## 日志在哪

```bash
# 结构化事件流（JSON Lines，一行一个事件）
tail -f /var/log/catamount/events.jsonl

# 人读的摘要（每 10s 刷一次）
tail -f /var/log/catamount/summary.log

# 单次会话的可重放记录
catamount replay --session /var/log/catamount/sessions/*.jsonl
```
