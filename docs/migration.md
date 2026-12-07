# 迁移指南

从别的做法迁到 catamount，或者从 catamount 旧版本迁到新版。按起点选一节。

## 从「全量工具塞 prompt」迁来

见 `recipes/18-migrate-from-tool-list.md`。三个要点：

1. 先量基线，小于 5k token 就别迁
2. 只迁「偶发用的」那 40%，常用的留在 prompt 里
3. 碰撞前缀会改工具名，提示词必须同步改

## 从 FUSE 直挂迁来

如果你现在自己写 FUSE 把 MCP 投成文件，迁到 catamount 能得到什么：

| 能力 | 自己写 FUSE | catamount |
|---|---|---|
| 命名空间编码 | 你自己定，容易出 bug | 单射编码 + 5 个用例验证 |
| 只读 errno | 容易混 `EIO`/`EACCES` | 统一 `EROFS` |
| 预算控制 | 没有 | nodes/bytes 双预算 |
| 碰撞处理 | 覆盖 or 随机 | 全部加前缀，裸名删 |
| 快照复现 | 难 | digest 稳定，可重放 |
| 帧协议 | 自己定 | 4096B 定长，带长度前缀 |

代价：如果你的场景有特殊需求（比如需要写、需要自定权限），catamount 不提供。

## 从 catamount 0.3 迁到 0.4

**配置**：全部向后兼容，新字段有默认值。唯一要注意：

```yaml
# 0.3 里这个字段叫 limits.max_nodes
# 0.4 改名为 catalog.max_nodes
```

旧字段名会在加载时报错并提示新名字，不静默忽略。

**快照**：`snapshot_version` 从 1 升到 2（加了 `config_digest` 字段）。
旧快照不能直接读，删了重建。快照是纯缓存，重建成本就是一次构建。

**API**：
- `Mount.handle_read(fd)` 删除。用 `Mount.read(fd, count)`
- `catalog.Budget` 移到 `catalog.budget`
- `errors.BudgetExceeded` 位置没变（一直是 `errors`，`budget` 里那个是别名）

**帧协议**：**没变**。这是硬承诺——改了就是破坏性变更，
外部程序会炸。所以 0.3 的帧 0.4 还能解。

**ioctl**：常量值没变（`0x50004d70` 等），但内部实现修正了方向位的计算。
0.3 有个 bug：`_IOC_WRITE` 存的是位位置而不段内取值，导致 `_IOW` 编出来的
number 少了 30 位移。如果你的代码硬编码了错误的旧值，**现在会不匹配**——
这是 bug 修复，不是回归。

## 从 catamount 迁出去

如果你发现 catamount 不适合（需要写、需要 ACL、需要跨机共享），
那大概率就是不适合。它是刻意做得窄的工具：

- 只读
- 单机
- 无权限模型
- 只投影，不加工

窄是有代价的，但换来的是「行为完全可预测」——这对基础设施类工具比功能多更重要。

## 相关

- `docs/ops/upgrade.md` — 升级的运维步骤
- `CHANGELOG.md` — 逐版本变更
- `adr/README.md` — 决策记录索引
