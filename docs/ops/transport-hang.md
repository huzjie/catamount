# 运维手册：传输层挂死

> 适用场景：MCP 子进程不返回，`mount` 或者某次 `read` 永远不返回

## 典型症状

没有超时的话，一个卡住的 MCP server 能让整条链路挂死——因为握手是同步的。
`transport-hang` 是最烦的一类故障，因为它**没有错误码**，就是不动。

catamount 的 transport 有三层防护：

1. `read_timeout_ms`：单次 `read` 的超时（默认 30000）
2. `handshake_timeout_ms`：`initialize` 握手的超时（默认 10000）
3. `watchdog`：如果子进程退出但管道没关，读会得到 EOF 而不是无限等


## 处置步骤

**第一步：确认是「真的慢」还是「挂了」**

`catalog --timing` 能区分。如果某台 server 的 `handshake_ms` 是 30000+
且每次都一样，那就是超时生效了，不是真慢。

**第二步：把超时调短，让失败快**

```yaml
mcp:
  read_timeout_ms: 5000
  handshake_timeout_ms: 3000
```

快速失败比慢慢成功更好——尤其在有 fallback 的场景。

**第三步：看子进程到底在干嘛**

```bash
# Linux：看子进程卡在哪个 syscall
cat /proc/$(pgrep -f 'mcp-server')/wchan
strace -p $(pgrep -f 'mcp-server') -f -e trace=all
```

常见原因：MCP server 在等 stdin 但它的 stdin 被 catamount 意外关闭了；
或者它在等一个网络请求（自己连上游超时了但没有自己的超时）。

**第四步：隔离那台 server**

`configs/default.yaml` 里把它 `enabled: false`，或者用 `named-mount.yaml` 单独挂，
把故障面控制在一台之内。


## 命令

```bash
# 短超时快速复现
python -m catamount --config configs/tight-budget.yaml doctor

# 带 debug 日志看握手到哪一步
python -m catamount --config configs/default.yaml --log-level debug doctor 2>&1 | head -50

# 用确定性 fixture 验证 transport 本身没问题（排除 catamount 的责任）
python examples/05_transport_hang.py

# 查子进程状态
ps -o pid,stat,wchan,cmd -p $(pgrep -f catamount)

```

## 回滚 / 兜底

超时配置改回默认（30000 / 10000）。如果确认是上游 server 的 bug，
在 `config.yaml` 里把它摘掉——catamount 对「某台 server 不可用」是容忍的，
会跳过它继续构建其余部分，但会在 `catalog --stats` 的 `skipped_servers` 里记一笔。

