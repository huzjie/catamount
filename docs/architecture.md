# 架构

## 分层

```
        ┌──────────────────────────────────────────┐
   CLI  │ cli.py  (18 个子命令)                    │
        ├──────────────────────────────────────────┤
   obs  │ prompt_audit / trace / probe / http / tui│
        ├──────────────────────────────────────────┤
   exec │ executor / jsonout / export / replay     │
        ├──────────────────────────────────────────┤
   vfs  │ mount / inode / handle / oserror_map     │
        ├──────────────────────────────────────────┤
  abi   │ frame (4096B) / ioctl / simulator        │
        ├──────────────────────────────────────────┤
 catalog│ builder / budget / paginate / refresh    │
        ├──────────────────────────────────────────┤
  mcp   │ client / jsonrpc / transport             │
        ├──────────────────────────────────────────┤
namespace│ codec / layout                          │
        └──────────────────────────────────────────┘
```

依赖方向严格单向向上。**没有跨层短路**：`vfs` 不认识 `mcp`，
`catalog` 不认识 `vfs`。唯一的例外是 `data/`（纯常量与 fixture），
任何层都可以 import 它，因为它没有状态。

## 一次挂载发生了什么

```
1. config.load()            读 YAML，套默认值，做 schema 校验
2. catalog.build_catalog()  逐服务器：
     transport = make_transport(spec)     # memory / stdio / http
     client.initialize()                  # 握手，确认 protocolVersion
     drain(client.list_tools)             # 翻页收干
     drain(client.list_resources)         # 翻页收干
     read_resource(uri) × N               # 逐资源取字节（见下）
     drain(client.list_prompts)
   合并到同一个 Catalog，同一本 BudgetLedger
3. catalog.freeze()          冻结：之后不允许再加节点（路径永不漂移）
4. namespace.build_paths()   给每个节点算路径，同时建正反两张表
5. vfs.Mount()               分配 inode（按 node id，保证硬链接语义）
```

### 为什么第 2 步要额外 read_resource

`resources/list` 只返回**元数据**（uri / name / mimeType），不返回字节。
如果只信 list 的结果，挂载后每个资源文件都是 0 字节。

catamount 的做法是对每个资源额外发一次 `resources/read`。失败时不从
`ls` 里删掉，而是标记 `forbidden` —— 因为"这个文件存在但你没权限读"
（open 返 `EACCES`）和"这个文件不存在"（`ENOENT`）对 agent 是两个完全
不同的信息。前者它会去找权限，后者它会去找别的地方。

## 预算账本

Catalog 有硬上限：262144 节点 / 64 MiB。账本是**边发现边记**的，不是
发现完再算。理由很简单：一个恶意或故障的服务器可能返回无限分页，
如果等发现完再检查，进程已经 OOM 了。

账本的估算方式是"每个节点按 (路径 + 元数据 JSON) 的字节数累加"。
这会**偏大**，因为多个资源共享同一段路径前缀（`resources/file/a/b/c` 的前缀
被算了 N 次）。偏大是刻意的：宁可提前报 `BudgetExceeded`，也不要在
真实内存耗尽时才发现。`doctor` 里有一项 `budget headroom` 专门打印余量。

## inode 分配

inode 按**节点 id** 分配，不按路径。这一条决定了硬链接语义：

```bash
ino=$(python -m catamount stats --config config.yaml | grep SKILL)
# skills/demo/SKILL.md 与 resources/skill/demo/SKILL.md 是同一个 inode
```

因为它们在 catalog 里是同一个 `Node`（skill 文件既是 `skills/` 下的一个
目录内容，也作为 resource 暴露一次）。如果按路径分配 inode，同一个逻辑
文件会有两个 inode，`stat` 出来的 `nlink` 是 1 而不是 2，`find -samefile`
会失效。

## handle 的快照语义

`open()` 时把文件内容**拷一份**进 handle。之后即使 catalog 被
`refresh` 刷新，这次读到的仍是 open 那一刻的内容。

这不是偷懒，是 POSIX 语义。真实文件系统里 `open` 之后 `read` 读到的是
"open 那一刻的 inode 内容"（除非有人写了它）。如果 catamount 在 `read` 时
才去 catalog 取，就会出现"读到一半内容变了"的情况——`cat` 一个 1 MB 文件
读到 600 KB 时服务器返回了新版本，前后两半来自不同版本。

## abi 帧协议

```
脚本侧                                   daemon 侧
  │ write(fd, chunk)  × N                  │
  │   chunk ≤ 4096                          │
  ├─────── APPEND ─────────────────────────►│ 累加到 pending buffer
  │                                         │ (超过 8 MiB 直接 EABI)
  ├─────── RUN ────────────────────────────►│ 封参 + 调工具
  │◄────── status (1/2/3/0) ────────────────┤
  │                                         │
  ├─────── NEXT ───────────────────────────►│ 返回一帧 4096B
  │◄────── frame ───────────────────────────┤
  │  循环直到返回空帧（全 0）               │
```

详见 `docs/abi.md`。
