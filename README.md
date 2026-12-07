# catamount

把任意 MCP 服务器挂成 **只读文件系统**，让 agent 用 `ls` / `cat` / `grep` 和一个
可执行的 `search` 脚本去发现工具，而不是把几百个 tool schema 一次性塞进上下文。

零依赖（纯标准库），Python 3.9+。

```
tools/                         ← 每个 MCP tool 变成一个可执行文件
  fetch_page                   ← 直接 ./tools/fetch_page --url=... 就是一次调用
  search_docs
resources/
  file/…                       ← 每个 resource 变成一个只读文件
skills/
  <name>/SKILL.md              ← 每个 skill 变成一个带 frontmatter 的文件
```

## 为什么需要这个

MCP 的工具发现有两个真实成本，都被低估了：

1. **上下文成本**。一个有 200 个工具的服务器，`tools/list` 的 JSON 就是几十万
   token。agent 每轮都要带着它，而实际只用到 1~2 个。
2. **发现成本**。模型要在 200 个名字里挑对的那个，靠的是"读 schema 猜语义"。
   而 `ls tools/ | grep -i page` 是一个它练了几十亿次的动作。

catamount 的做法是把"发现"从**读 JSON**换成**走文件系统**。文件系统的好处是它是
agent 的训练分布里最密的接口：`ls`、`cat`、`grep`、`find` 全部零样本可用。

## 30 秒跑起来

```bash
git clone https://github.com/huzjie/catamount && cd catamount

# 1. 自检（10 项，含 ioctl 帧协议与 VFS 语义）
python -m catamount doctor

# 2. 挂载内置 fixture 并浏览
python -m catamount mount --config config.yaml
python -m catamount ls   --config config.yaml /
python -m catamount cat  --config config.yaml tools/fetch_page

# 3. 真的执行一个工具
python -m catamount tool-run --config config.yaml fetch_page --url=https://example.com

# 4. 跑评测（10 个任务，验 VFS 语义而非"能不能 import"）
python -m catamount eval --suite core
```

`doctor` 的预期输出：

```
catamount doctor — 10/10 项通过
✅ abi ioctl numbers   APPEND=0x50004d70 RUN=0x00004d71 NEXT=0x90004d72
✅ mount end-to-end    根 4 条 / 节点 10 / 首个文件 32B
```

## 核心设计：三个必须做对的地方

### 1. URI → 路径必须是单射，且不能逃逸

MCP 的 URI 空间比 POSIX 路径**大**：它允许 `..` 作为普通段、允许空段、
允许大小写不敏感冲突、允许任意层级。映射到路径时有两个必错点：

| 输入 | 若直接拼 | 后果 | catamount 的做法 |
|---|---|---|---|
| `file:///a/../b` | `a/../b` | 逃出挂载点 | 段级转义 `%2E%2E` |
| `file:///a//b` | `a//b` | 空段被吞 | 空段 → `~empty` |
| `foo:bar` | `foo:bar` | 与 `:` 前缀冲突 | 非层级 → `~opaque-…` |
| 两个 URI 只差大小写 | 同名 | 静默覆盖 | 超长 digest 后缀 |

**判据不是"看起来对"，而是 `decode(encode(x)) == x` 对每个 URI 成立**，
并且 `encode(x)` 的每个段都不等于 `.` 或 `..`。`eval --suite naming` 就是跑这个。

### 2. 只读必须是真的只读

`open(O_WRONLY)`、`unlink`、`mkdir`、`rename` 全部返回 `EROFS`。**不能返回 EIO** ——
EIO 会让 agent 以为"文件系统坏了，重试可能好"，于是它开始重试；EROFS 是一个
明确的"这条路不存在"，它会立刻换策略。这是本项目的核心 UX 决策之一。

### 3. 工具执行走 ioctl 帧协议，不走 HTTP

工具调用需要双向流：参数可能 8 MiB，输出可能任意长。catamount 学的是
FUSE 的 ioctl 帧协议：

```
APPEND(payload) → RUN → NEXT 循环 → 空帧 = EOF
```

`RUN` 的返回码必须能区分三种情况：`1` JSON 成功、`2` 工具错误、
`3` 纯文本。**`1` 和 `3` 不能合并** —— "工具输出恰好是一个 JSON 字符串"和
"工具输出是一段纯文本"在调用方看来完全不同，合并必然有一边猜错。

`python -m catamount abi numbers` 打印这三个请求号，`abi simulate` 用内核替身
把 1 字节 / 4092 字节 / 4093 字节 / 8 MiB / EOF 前最后一帧全部跑一遍。

## 命令一览

```bash
python -m catamount version      # 版本
python -m catamount init         # 生成默认配置
python -m catamount config       # 打印/校验配置
python -m catamount mount        # 发现并（可选）导出
python -m catamount ls  / cat / search
python -m catamount tool-run     # 执行工具
python -m catamount search-run   # search 脚本 helper
python -m catamount prompt       # 运行时提示词 + 审计
python -m catamount manifest     # 完整挂载清单
python -m catamount bench        # 基准（4 个套件）
python -m catamount doctor       # 自检
python -m catamount serve        # HTTP 控制面
python -m catamount stats        # 挂载统计
python -m catamount replay       # 回放并比对 digest
python -m catamount probe        # 探测服务器原始返回
python -m catamount abi          # ioctl 帧诊断
python -m catamount export       # 导出成真实文件
python -m catamount eval         # 评测
```

## 用提示词驯服它

`catamount prompt` 输出一段可以直接放进 system prompt 的说明，告诉模型
"你的工具在 tools/ 下，用 ls 找，用 ./tools/x --help 看参数"。这段提示词
比 200 个 tool schema 短两个数量级。

```bash
python -m catamount prompt --config config.yaml
python -m catamount prompt --config config.yaml --audit   # 检查提示词里有没有泄漏内部路径
```

## 目录

```
catamount/
  namespace/   URI ↔ 路径（codec.py, layout.py）
  catalog/     发现、合并、预算账本、分页、缓存
  mcp/         JSON-RPC / 传输 / 客户端
  vfs/         inode、handle、mount、errno 映射
  abi/         4096 字节帧 + ioctl 编解码 + 内核替身
  tools/       argv 编解码、help 渲染、Bash 脚本编译、后台作业
  exec/        执行器、JSON 输出整形、导出、回放
  obs/         提示词审计、trace、probe、HTTP、TUI
  eval/        10 个任务 / 4 个套件 / 3 种报告格式
  bench/       4 套件基准
  data/        常量、errno 表、保留名、扩展名、fixture
```

## 已验证的数字

| 项 | 值 |
|---|---|
| doctor | 10/10 |
| eval core | 10/10（52 ms） |
| eval naming | 4/4 |
| eval runtime | 3/3 |
| eval smoke | 5/5 |
| 编译 | `compileall` 0 错误 |
| 依赖 | 无（stdlib only） |

## License

MIT
