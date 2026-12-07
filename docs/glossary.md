# 术语表

本仓里出现的所有专有名词。按拼音/字母混排，找得到就行。

## A

**ABI** — Application Binary Interface。这里特指 `catamount/abi/` 那层：
4096 字节定长帧 + ioctl 编码 + 模拟器。给外部程序（C、Go、Rust）用的接口，
不是 Python API。

**argv 编译** — 把「工具调用」编译成一个可执行脚本的过程。
`tools/compiler.py` 负责把 `(tool_path, argv)` 变成一段 bash heredoc。

## B

**baseline** — 对比基线。在 token 场景里特指「全量工具塞 prompt」的消耗。
拿弱基线比出好看的节省率是自欺欺人，所以 baseline 必须诚实。

**budget（预算）** — catalog 构建的上限。两个维度：`max_nodes`（节点数）
和 `max_bytes`（payload 字节）。**在超限的那一刻停**，不是超完才报。

## C

**catalog** — 对 MCP 命名空间的完整快照。惰性构建，边发现边记。
一旦构建（或 `--prebuild`）完成，就是冻结的只读视图。

**collision（碰撞）** — 两台 server 提供同名工具。策略：全部加 `__` 前缀，
裸名主动删除。另一个策略 `prefer-first` 存在但不推荐。

**cursor 分页** — 大目录的分页方式。`ls_page(path, limit, cursor)` 返回
`(items, next_cursor)`。比 `offset` 好，因为不用重扫。

## D

**digest** — 快照内容哈希，16 位十六进制。**与遍历顺序无关**，
所以可以跨会话比对。三个不同读序列得到同一个 digest 是设计目标，不是巧合。

## F

**fixture** — 进程内的确定性 MCP server。数据硬编码、响应时间 0、
可注入故障。`testkit/fixture.py`。测试和 CI 的基础。

**帧（frame）** — ABI 层的传输单元。固定 4096 字节：
`[4B 小端长度][净荷][补零]`。**每帧都带长度前缀**，不靠去尾部零字节推断边界。

## H

**hardlink（硬链接）** — 同一个 MCP resource 在不同路径下出现时共用 node id，
进而共用 inode。`skills/demo/SKILL.md` 和 `resources/skill/demo/SKILL.md`
是同一个 inode，这不是 bug。

**heredoc** — argv 编译的输出形式。把工具调用包成
`python -m catamount exec --tool <path> <<'EOF' ... EOF`。

## I

**inode** — 文件系统层的对象标识。catamount 按 **node id** 分配 inode，
所以同 node id → 同 inode → 硬链接语义自然成立。

**ioctl** — 给外部程序的控制通道。编码遵循 Linux 的
`[31:30]dir | [29:16]size | [15:8]type | [7:0]nr`。三个标准值：
`APPEND=0x50004d70`、`RUN=0x90004d72`、`NEXT=0x00004d71`。

## N

**node id** — catalog 节点的序号，按发现顺序分配。决定 inode、决定快照
可比对性。`refresh` 时尽量保持稳定（除非 `--no-id-preserve`）。

## P

**POSIX 语义** — 这里指 `readdir` 含 `.`/`..`（根没有 `..`）、`open` 固定快照、
写操作返回 `EROFS` 绝不 `EIO`。这几条是「让上层代码不用写特殊分支」的关键。

**prebuild** — 预先构建快照并落盘。运行时直接加载，跟 MCP server 解耦。
代价是快照可能过期。

## R

**refresh** — 重建 catalog。建新快照再原子替换。旧 handle 默认继续可读
（引用计数），除非配 `refresh_invalidate_handles: true`。

**readonly（只读）** — 四个写入口（`open(O_WRONLY)`/`mkdir`/`unlink`/`rename`）
全部返回 `EROFS`(30)。不用 `EACCES`，因为 POSIX 说只读文件系统就是 `EROFS`。

## S

**skipped_servers** — 不可达被跳过的 server 列表，含 `name` 和 `reason`。
**非空就要报警**——因为降级是静默的。

**snapshot** — 见 prebuild。

## V

**VFS** — Virtual File System。`catamount/vfs/` 那层，纯 Python，
不依赖 FUSE。可以在没有内核支持的环境里用。

## 缩写

| 缩写 | 全称 | 一句话 |
|---|---|---|
| MCP | Model Context Protocol | 模型上下文协议 |
| VFS | Virtual File System | 虚拟文件系统 |
| ABI | Application Binary Interface | 二进制接口 |
| ADR | Architecture Decision Record | 架构决策记录 |
| EROFS | Errcode Read-Only File System | errno 30，只读 |
| EIO | Errcode I/O | errno 5，硬件/驱动层错误，catamount 永不返回 |
