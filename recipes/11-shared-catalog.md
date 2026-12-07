
# 配方 11：多个 agent 共享同一挂载

## 场景

三个 agent 同时要查同一批工具。每个都建一份 catalog 是浪费。

## 方案 A：HTTP 控制面（推荐）

```yaml
# configs/http-gateway.yaml
obs:
  http: 8765
server:
  - name: docs
    transport: memory
    fixture: docs
```

```bash
python -m catamount serve --config configs/http-gateway.yaml
```

三个 agent 都打同一个端点：

```bash
curl localhost:8765/health
curl "localhost:8765/ls?path=tools"
curl "localhost:8765/v1/search?q=page"
curl -X POST localhost:8765/v1/call -d '{"tool":"fetch_page","args":{"path":"/a"}}'
```

## 方案 B：导出静态快照

```bash
python -m catamount export --config config.yaml --out /shared/snapshot
```

三个 agent 读同一个目录。**只读、无状态、零协调**。

代价：快照是静态的，服务器更新后要重新导出。

## 为什么 HTTP 方案要小心

HTTP 控制面是**单进程单挂载**。它适合"多个 agent 读同一份数据"，
不适合"多个 agent 各配各的服务器"。

如果需要后者，起多个进程、多个端口，用 nginx 或 K8s Service 分流。

## 并发安全

读操作（`ls` / `cat` / `search`）完全安全：catalog 构建完就冻结了
（`freeze()`），之后不会被改。

工具调用是并发的：`Executor` 每次调用独立的 transport 会话。
但**工具自己可能不是线程安全的**（比如写同一个文件）。这不在挂载器
的责任范围内。

## 边界

- 控制面没有认证。**不要暴露到公网**。
- 一个进程崩溃，所有 agent 断。要高可用就上 K8s（`deploy/k8s/` 有
  2 副本 + PDB + HPA）。
- `memory` transport 的 fixture 是进程内的，多进程之间不共享。要真共享
  就用 `stdio` / `http` 连同一台上游服务器。
