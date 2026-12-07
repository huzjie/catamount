# 17 · MCP server 卡住了怎么查

**场景**：`mount` 不返回，或者挂在某个 `read` 上不动。没有错误码，就是不动。

## 第一步：区分「慢」和「挂」

```bash
python -m catamount --config configs/default.yaml catalog --timing
```

看 `handshake_ms`：

- 每次都接近 `handshake_timeout_ms`（默认 10000）→ 超时生效了，是挂
- 忽大忽小但都在几百毫秒 → 只是慢

## 第二步：找到是哪台

`--timing` 输出里 `handshake_ms` 明显突出的那台就是。

## 第三步：看子进程在干嘛

```bash
# 找到 MCP server 进程
pgrep -af 'mcp-server'

# 它在等什么 syscall
cat /proc/<pid>/wchan

# 完整追踪
strace -p <pid> -f -e trace=read,write,poll,select
```

**最常见的三种**：

1. **卡在 `read(0, ...)`**：它在等 stdin，但 catamount 已经关了写端。
   这是 catamount 的 bug 或者 server 没处理 EOF。server 应该读到 EOF 就退出。
2. **卡在 `poll` / `epoll_wait`**：它在等自己的上游网络请求，而自己没有超时。
   这是 server 的问题，不是 catamount 的。
3. **卡在 `write`**：管道缓冲区满了，说明有大量输出但没人读。
   catamount 的 read 循环应该有超时，这里没生效就是 catamount 的 bug。

## 第四步：让它快速失败

```yaml
mcp:
  read_timeout_ms: 5000
  handshake_timeout_ms: 3000
  skip_failed_servers: true
  failed_server_cooldown_ms: 60000
```

快速失败 + 跳过，比慢慢成功好。至少挂载点能用（虽然少了那台）。

## 第五步：排除 catamount 的责任

```bash
python examples/05_transport_hang.py
```

这个示例用确定性 fixture 模拟各种卡住的情况，如果它能正常报错退出，
说明 catamount 的 transport 逻辑没问题，问题在上游 server。

## 别忘了

`skip_failed_servers: false` 会让一台 server 挂掉整个挂载。**永远不要设成 false**。

## 相关

- `docs/ops/transport-hang.md`
- `catamount/mcp/transport.py`
