# Changelog

## 1.0.0

首个完整版本。

### 命名空间
- URI → POSIX 路径单射编码：点段 `%2E%2E`、空段 `~empty`、非层级 `~opaque`、
  后缀 `~suffix`、父子冲突 `~value`、超长 `-<digest8>`
- `decode(encode(u)) == u` 对 8 条恶心 fixture 全部成立
- 跨服务器同名工具加 `<server>:` 前缀；服务器内唯一名保持原样

### catalog
- 多服务器合并到同一 Catalog 与同一本预算账
- 预算：262144 节点 / 64 MiB，边发现边记账（共享前缀导致估算偏大，账本保守）
- 分页 `drain()` 把 `nextCursor` 循环收干
- `Cache` 是 LRU（256 条）+ TTL，`Subscription` 支持 `resources/subscribe`

### vfs
- inode 按 node id 分配 → `skills/x/SKILL.md` 与 `resources/skill/x/SKILL.md` 同 inode
- `open` 拿固定快照：文件在 open 与 read 之间被刷新不影响本次读
- `readdir` 含 `.` / `..`
- 只读四种写操作返回 `EROFS`（**绝不 EIO**）

### abi
- 4096 字节定长帧，净荷 4092
- `APPEND` / `RUN` / `NEXT` 三个 ioctl，四段编码 `[31:30]dir|[29:16]size|[15:8]type|[7:0]nr`
- 方向段取值 1=WRITE（bit30）、2=READ（bit31），与 `<asm-generic/ioctl.h>` 一致
- `KernelSimulator` 内核替身：1B / 4092B / 4093B / 8MiB / EOF 全边界

### tools
- `argv` 双向编解码，支持 typed coercion
- `help.py` 从 inputSchema 渲染 help 文本，heredoc 用带引号 tag 防注入
- `compiler.py` 生成 Bash 脚本（shebang + 参数解析 + JSON 输出）
- `jobs.py` 后台作业表 + 流

### exec
- `Executor` 支持服务器外独立调用
- `jsonout.py` 按 shape 整形输出（text / json / table）
- `export_tree` 导出成真实文件 + `verify_export` + `digest_tree`
- `Recorder` / `Player` 回放，默认操作序列可复现

### obs
- `prompt_audit` 检查提示词里有没有泄漏内部路径 / token
- `trace` 环形缓冲 512 条
- `probe` 探测服务器原始返回（握手 / 分页 / 能力）
- `http` 控制面（`/health` `/mount` `/ls` `/cat` `/tool` `/stats`）
- `tui` 纯文本浏览

### eval
- 10 个任务，4 个套件（smoke / core / naming / runtime）
- 报告 3 种格式（json / markdown / tsv）
- `collision` 任务用 deepcopy 真的造两份同名工具，不靠 fixture 碰巧撞上

### bench
- 4 套件：small / wide / deep / collide
- 报 p50 / p90 / p99

### 已验证
- doctor 10/10
- eval core 10/10（52 ms）、naming 4/4、runtime 3/3、smoke 5/5
- `compileall` 0 错误
- 依赖：无

### 修过的真 bug
- ioctl 方向段：曾把 `_IOC_WRITE = 1<<30` 当常量，与 `size<<16` 相加得
  `0x50000000`，方向段被污染。根因是"取值 1"与"位位置 30"混写。
  修复：常量只存段内取值，位移只在 encode 里做一次，并加 `size <= 0x3FFF` 断言。
- `resources/list` 只返回元数据不含字节 → 挂载后资源内容全为 `b''`。
  修复：`discover` 里对每个资源额外 `read_resource`，失败标 `forbidden`
  （open 返 EACCES）而不是从 `ls` 里删掉。
- `add_tool` / `add_resource` 曾存 `node.as_dict() | {"ref": node}`，
  导致消费方 `tool["name"]` 报 `'Node' object is not subscriptable`。
  修复：只存 `{"ref": node}`，消费方统一属性访问。
- `bench/run.py` 循环用了局部名 `repeat` 而非 `rep` → TypeError NoneType。
- `config/__init__.py` 缺 `dump` 导出 → ImportError。
- heredoc 重定向头写了两遍 → `command not found`。修复：`build_heredoc`
  只输出正文 + 结束 tag，调用方拼 `$(cat <<'TAG'`。
