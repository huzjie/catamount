
# 配方

每个配方针对一个具体场景。形状固定：

1. **场景** —— 什么情况下用
2. **配置 / 命令** —— 可直接复制的代码
3. **期望输出** —— 跑出来应该看到什么
4. **为什么** —— 为什么这样配，不这样配会怎样
5. **边界** —— 什么情况下这个配方不适用

| 配方 | 场景 |
|---|---|
| [01-tool-catalog-too-big](01-tool-catalog-too-big.md) | 200+ 工具，上下文塞不下 |
| [02-resources-only-server](02-resources-only-server.md) | 服务器只提供资源，没有工具 |
| [03-two-servers-same-names](03-two-servers-same-names.md) | 两个服务器有同名工具 |
| [04-nasty-uris](04-nasty-uris.md) | URI 里有 `..` / 空段 / 非层级 |
| [05-binary-resources](05-binary-resources.md) | 资源是图片/zip 等二进制 |
| [06-huge-tool-args](06-huge-tool-args.md) | 参数超过 8 MiB |
| [07-agent-system-prompt](07-agent-system-prompt.md) | 怎么给 agent 写提示词 |
| [08-offline-snapshot](08-offline-snapshot.md) | 要离线可查的静态快照 |
| [09-ci-smoke](09-ci-smoke.md) | CI 里跑最小健康检查 |
| [10-debug-hang](10-debug-hang.md) | 挂载卡住了怎么查 |
| [11-shared-catalog](11-shared-catalog.md) | 多个 agent 共享同一挂载 |
| [12-cost-of-discovery](12-cost-of-discovery.md) | 量化"省了多少 token" |
