# 架构决策记录

一个决策一篇。格式：背景 / 选项 / 决定 / 理由 / **代价** / 怎么验证。

代价那一段是重点。不写代价的 ADR 是宣传材料，不是决策记录。

| 编号 | 决策 | 一句话 |
|---|---|---|
| [0001](0001-mount-as-filesystem.md) | 挂成文件系统而非工具路由器 | `ls` 是零样本接口，检索不是 |
| [0002](0002-uri-path-injection.md) | URI→路径单射且不逃逸 | 可读性优先，只在超长时用 digest |
| [0003](0003-ioctl-frame-protocol.md) | 工具调用走 ioctl 帧 | 每个边界都能穷举 |
| [0004](0004-readonly-erofs.md) | 只读返 EROFS 而非 EIO | EIO 会让 agent 浪费 10 轮重试 |
| [0005](0005-budget-ledger.md) | 预算边记边查且保守 | 宁可误拒，不要 OOM |
| [0006](0006-snapshot-handle.md) | open 时拷贝内容 | 半个旧版本 + 半个新版本 = 数据损坏 |
| [0007](0007-inode-by-node-id.md) | inode 按 node id 分配 | 同一逻辑文件必须同 inode |
| [0008](0008-frozen-namespace.md) | 构建完立即冻结 | 遍历期间结构不能变 |
| [0009](0009-zero-dependency.md) | 零依赖，手写 mini-YAML | 沙箱里多一个依赖多一个装不上 |
| [0010](0010-eval-over-unittest.md) | 自带 eval runner | 评测报告是产品的一部分 |
| [0011](0011-taxonomy-of-names.md) | 三段式根目录 | 第一问是"我能干什么" |

## 怎么读

如果只读一篇，读 0001（为什么做这件事）和 0004（为什么这个 errno
值得写一篇 ADR）。这两篇决定了项目的性格。

如果要改代码，先读对应的 ADR。ADR 说"选 B 不选 A"的地方，如果
你要改回 A，需要在 PR 里说明为什么当初的代价不再成立。
