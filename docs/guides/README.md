# 场景指南索引

运维手册回答「坏了怎么修」，场景指南回答「我想做 X，该从哪下手」。

| 指南 | 一句话 |
|---|---|
| [agent-tool-discovery.md](agent-tool-discovery.md) | 让 agent 用 `ls`/`cat` 找工具，而不是把工具全塞进上下文 |
| [skill-as-files.md](skill-as-files.md) | 把 prompt/skill 当文件挂给 agent，改文件即改行为 |
| [readonly-sandbox.md](readonly-sandbox.md) | 用只读挂载给 agent 造一个「只能看不能摸」的世界 |
| [multi-server-federation.md](multi-server-federation.md) | 多台 MCP server 挂成一个命名空间 |
| [snapshot-replay.md](snapshot-replay.md) | 把某次线上快照固定下来，做离线复现和回归 |
| [cost-instrumentation.md](cost-instrumentation.md) | 量出「省了多少 context token」 |
| [testing-with-fixtures.md](testing-with-fixtures.md) | 不连真 server 也能测，用确定性 fixture |
| [embedding-in-app.md](embedding-in-app.md) | 在已有应用里进程内挂 catamount，不起独立进程 |
| [large-catalog.md](large-catalog.md) | 十万级节点的组织方式 |
| [security-model.md](security-model.md) | 信任边界在哪，什么能挂什么不能挂 |

## 选型速查

- **只是想省 context** → agent-tool-discovery
- **想让行为可改而不改代码** → skill-as-files
- **想限制 agent 的破坏面** → readonly-sandbox
- **一堆 server 想统一入口** → multi-server-federation
- **线上出了问题要复现** → snapshot-replay
- **要向上汇报收益** → cost-instrumentation
