
# API 参考

按模块分层，与 `catamount/` 目录一一对应。

## 分层

| 层 | 模块 | 一句话 |
|---|---|---|
| L1 | [`namespace`](namespace.md) | URI ↔ 路径，可逆且不逃逸 |
| L1 | [`data`](data.md) | 常量、errno 表、保留名、fixture |
| L1 | [`errors`](errors.md) | 异常层级，每个带 hint |
| L2 | [`mcp`](mcp.md) | JSON-RPC / 传输 / 客户端 |
| L2 | [`catalog`](catalog.md) | 发现、合并、预算、分页、缓存 |
| L2 | [`config`](config.md) | mini-YAML 解析 + schema 校验 |
| L3 | [`vfs`](vfs.md) | inode、handle、mount、errno 映射 |
| L3 | [`abi`](abi.md) | 4096 字节帧 + ioctl + 内核替身 |
| L3 | [`tools`](tools.md) | argv、help、脚本编译、后台作业 |
| L4 | [`exec`](exec.md) | 执行、JSON 整形、导出、回放 |
| L4 | [`obs`](obs.md) | 提示词审计、trace、probe、HTTP、TUI |
| L5 | [`eval`](eval.md) | 10 任务 / 4 套件 / 3 报告格式 |
| L5 | [`bench`](bench.md) | 4 套件基准，p50/p90/p99 |
| L5 | [`cli`](cli.md) | 18 个子命令 |
| — | [`testkit`](testkit.md) | 确定性 fixture 服务器 |

依赖方向严格单向向上。`vfs` 不认识 `mcp`，`catalog` 不认识 `vfs`。
唯一例外是 `data/`（纯常量，无状态），任何层都可以 import。
