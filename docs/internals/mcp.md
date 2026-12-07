# 实现笔记：`catamount/mcp/`

## 职责

把 MCP server 的 JSON-RPC 能力封装成本地 Python 对象。对外隐藏「子进程 vs HTTP」的差异。

## 关键文件

| 文件 | 内容 |
|---|---|
| `jsonrpc.py` | 请求/响应/错误的编码与解析，含 id 匹配 |
| `transport.py` | stdio 子进程 + HTTP 两种实现，超时/看门狗 |
| `client.py` | 对上层暴露 `list_tools()` / `list_resources()` / `call_tool()` |

## 数据流

```
client.list_tools()
  → jsonrpc.request("tools/list", params={})
  → transport.write(bytes)         # 带长度头或 JSON-RPC framing
  → transport.read_until_eof()     # 带 read_timeout_ms
  → jsonrpc.parse_response()
  → [Tool, Tool, ...]
```

握手只做一次：`initialize` → `notifications/initialized`。
之后的能力列表在 `client` 里缓存，不再重复问。

## 不变量

1. **一次会话一次握手**。重复 `initialize` 是协议错误。
2. **超时必须有**。没有超时的一次卡死会让整条链路挂住，因为握手是同步的。
3. **子进程退出 → 读到 EOF 而不是无限等**。看门狗负责。
4. **`errors` 与 `exception` 分离**：协议层错误（JSON-RPC error）走返回值，
   传输层故障（管道断、超时）走异常。混在一起上层的错误处理就没法写。

## 踩过的坑

**stdin 关不掉导致挂死**

子进程如果没处理 stdin EOF，`close()` 之后它继续跑，而父进程的 read 在等。
解法是 `terminate()` → 等 `terminate_timeout_ms` → `kill()`。三级降级。

**HTTP 传输的 `Content-Length` 陷阱**

MCP 的 HTTP 传输是「一个 POST 一个响应」，但有些实现会返回
`Transfer-Encoding: chunked`。如果你的读取按 `Content-Length` 来，
拿到的是空 body。解法：优先看 `Transfer-Encoding`。

**并发握手的代价**

`concurrency > 1` 能加速握手，但会让 catalog 构建顺序不确定
→ `node_id` 分配不确定 → `digest` 不稳定 → 快照不可复现。
所以并发只用在握手阶段，catalog 构建必须串行。

## 接着读

`docs/ops/transport-hang.md` 是运维侧排障；
`examples/05_transport_hang.py` 用 fixture 演示各种卡住的情况；
`testkit/fixture.py` 是测试用的确定性 server。
