# testkit — 确定性 fixture 服务器

## 职责

一个不依赖网络的 MCP 服务器实现，用于测试与示例。确定性是硬要求。

## 关键符号

| 符号 | 作用 |
|---|---|
| `FixtureServer(data)` | 从 fixture dict 建服务器 |
| `.handle(msg) -> dict` | 处理一条 JSON-RPC |
| `build_from_fixture(name)` | 从 `fixtures.get()` 建 |
| `main()` | stdio 入口（`python -m catamount.testkit`） |

## 用法

```python
from catamount.testkit.server import FixtureServer
from catamount.data import fixtures

server = FixtureServer(fixtures.get("docs"))
cat = build_catalog(specs, handler_factory=lambda spec: server.handle)
```

## 不变量

1. **确定性**。同一请求同一响应，逐字节一致。不许 `random` / `time`。
2. **`handler_factory` 返回 `.handle`**，不是 server 对象。
3. **fixture 有 4 个**：`docs` / `local` / `kb` / `nasty`。

## 什么时候别用它

- 不要用它测性能（它是纯 Python dict 处理，不代表真实服务器）。
- 不要在 fixture 里加非确定性内容——会破坏回放 digest。
