# FAQ

## 为什么不直接用 MCP 客户端，非要做文件系统？

因为**发现**和**调用**是两个问题。调用 MCP 已经有成熟做法；发现没有。
把 200 个 schema 塞进上下文，是"调用"思路的延伸，但它解的是错的问题。

`ls` / `grep` 是 agent 训练分布里最密的接口。用它能省掉两个数量级的
上下文，并且选错率更低。

## 只读会不会不够用？

大多数场景不够用的是**写回 MCP 服务器**，而不是"在挂载点里写"。前者
catamount 不做（也不打算做）；后者用 `/tmp` 就好：

```bash
./tools/fetch_page --url=https://x > /tmp/page.html
grep -i "error" /tmp/page.html
```

agent 拿到的是"读的能力 + 一个可写的临时区"，这已经够覆盖 90% 的
探索任务。

## 为什么零依赖？

三个理由：

1. 挂载点是要在 agent 的沙箱里跑的，多一个依赖多一个装不上的理由
2. 依赖会让"这个 bug 到底在我这还是在库里"变成日常
3. 自己要用的东西其实很少：JSON-RPC 是 200 行，YAML 是个子集，512 行的
   HTTP 服务器够用

`config.yaml` 的解析器是手写的 mini-YAML（见 `config/loader.py`），只支持
本项目用到的子集：嵌套 dict、`- ` 列表、`key: value`、注释、行内 `[1,2]`。

## 支持哪些 transport？

- `memory` — 进程内，用 fixture 直接喂，最快，用于测试
- `stdio` — 起子进程，走 stdin/stdout，最常见
- `streamable http` — POST + SSE

`mcp/transport.py` 里三个类，`make_transport` 按 spec 的 `transport` 字段选。

## 工具执行超时怎么办？

`tools.default_timeout_s`（默认 120）和每个工具自己的超时。超时后
`NEXT` 开始返空帧，`RUN` 的 status 是 2（tool_error），payload 里有
`{"error": "timeout"}`。

用 `--background` 把长调用扔到后台，用 `stats` 看进度。

## 为什么 `abi numbers` 里 APPEND 是 0x50004d70 而不是 0x40004d70？

因为方向段**取值 1 = WRITE，落在 bit30**。`1 << 30 = 0x40000000`。
再加上 `4096 << 16 = 0x10000000`（4096 = 2^12，12+16=28，落 bit28），
两者相加得 `0x50000000`。

所以 `_IOW('M', 0x70, char[4096]) = 0x50004d70`。

（这个坑踩了五次，因为一直以为是运算写错了，其实是"取值"和"位位置"
两个概念搞混。详见 `docs/abi.md`。）

## 预算超了会怎样？

`BudgetExceeded`，进程在**发现过程中**就退出，不会等发现完再检查。
默认 262144 节点 / 64 MiB。

调大之前先想想：真的需要 26 万个节点吗？如果服务器返回的是
"每个 API endpoint 一个 resource"，那通常意味着这个服务器本身设计
有问题——26 万个 endpoint 不是一个 agent 能有效探索的规模。
可以按 tag 或前缀过滤，只挂一部分。

## 怎么接一个真实的 MCP 服务器？

```yaml
servers:
  - name: filesystem
    transport: stdio
    command: npx
    args: ["-y", "@modelcontextprotocol/server-filesystem", "/tmp"]
```

```bash
python -m catamount probe --config config.yaml    # 先看它返回什么
python -m catamount mount --config config.yaml
python -m catamount ls --config config.yaml /
```

`probe` 会打印握手结果、capabilities、第一页工具名——比直接挂载更容易
定位"是服务器的问题还是挂载器的问题"。

## 怎么导出成真实文件？

```bash
python -m catamount export --config config.yaml --out ./artifacts/tree
find ./artifacts/tree -type f | head
```

导出会校验 digest，不一致直接报错。用于"把挂载结果做成静态快照，
之后不需要服务器也能查"。

## 为什么 herdlink 的 nlink 是 2？

因为 `skills/x/SKILL.md` 和 `resources/skill/x/SKILL.md` 在 catalog 里是
同一个 Node，inode 按 node id 分配，所以是同一个 inode，两个路径。

这不是 bug，是设计。agent 用 `find -samefile` 时应该看到这个事实。

## 有中文吗？

提示词、错误 hint、doctor 输出、文档都是中文。代码注释中文，标识符英文。
