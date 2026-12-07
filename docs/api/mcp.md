# mcp — 协议层

## 职责

JSON-RPC 2.0 子集、三种传输、最小客户端。够用即可，不追求完整规范覆盖。

## 关键符号

| 符号 | 作用 |
|---|---|
| `jsonrpc` | 请求/响应/错误构造与校验 |
| `MemoryTransport` | 进程内，直接调 handler |
| `StdioTransport` | 子进程 stdio |
| `StreamableHttpTransport` | POST + SSE |
| `make_transport(spec, handler_factory=)` | 按 spec 选 |
| `Client(transport, name=, timeout_ms=)` | 客户端 |
| `Client.initialize()` | 握手 |
| `Client.list_tools` / `read_resource` | 能力调用 |
| `Session.call(method, params)` | 单次 RPC |

## 用法

```python
from catamount.mcp.transport import make_transport
from catamount.mcp.client import Client

transport = make_transport({"name": "x", "transport": "stdio",
                            "command": "npx", "args": ["-y", "server"]})
client = Client(transport, name="x", timeout_ms=30000)
info = client.initialize()
print(info["serverInfo"])
client.close()
```

## 不变量

1. **`memory` transport 的 `handler_factory` 返回的是 `.handle` 方法**，
   不是 server 对象本身（返回对象会 `'FixtureServer' object is not callable`）。
2. **握手先于一切**。`initialize` 失败就别往下走。
3. **超时是必填项**。没有超时的客户端会在服务器 hang 时永久阻塞。

## 什么时候别用它

- 不要用它做完整的 MCP 规范实现（sampling / roots / logging 之类
  还没覆盖）。
- 不要在生产里用 `StreamableHttpTransport` 做高并发（它是够用级）。
