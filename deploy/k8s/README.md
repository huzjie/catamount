
# Kubernetes 部署

```bash
kubectl apply -k deploy/k8s/
kubectl -n catamount rollout status deploy/catamount
kubectl -n catamount port-forward svc/catamount 8765:8765
curl localhost:8765/health
```

清理：

```bash
kubectl delete -k deploy/k8s/
```

## 文件说明

| 文件 | 作用 |
|---|---|
| `namespace.yaml` | 独立命名空间 |
| `configmap.yaml` | 挂载器配置（内联 YAML） |
| `deployment.yaml` | 2 副本，只读根文件系统，非 root，drop ALL capabilities |
| `service.yaml` | ClusterIP 8765 |
| `hpa.yaml` | 2~6 副本，CPU 70% / 内存 80% |
| `networkpolicy.yaml` | 默认拒绝，只放行 8765 入站 + DNS 出站 |
| `pdb.yaml` | 最少 1 可用，节点排空时不至于全挂 |

## 几个刻意的选择

**`readOnlyRootFilesystem: true` + `emptyDir` 挂 `/tmp`**：catamount 除了
`/tmp` 不需要写任何地方。把根文件系统设成只读，能挡住"某个依赖想写
缓存目录"这类意外。

**`startupProbe` 单独配 30 × 2s**：`/health` 会在启动时做一次轻量自检，
冷启动慢一点是正常的。用 startupProbe 隔离，避免 liveness 过早杀掉容器。

**`networkpolicy` 只放行 DNS 出站**：因为 `configmap.yaml` 里配的是
`memory` transport（进程内 fixture），不需要出站。如果换成 `stdio`（起子
进程）也不需要出站；只有 `http` transport 需要放行上游地址。

**HPA 看内存也看 CPU**：catalog 构建是 CPU 密集（编码 + 路径计算），
但内存占用与节点数成正比。两个指标都会成为瓶颈。

## 换成真实 MCP 服务器

改 `configmap.yaml` 的 `servers`：

```yaml
servers:
  - name: fs
    transport: stdio
    command: npx
    args: ["-y", "@modelcontextprotocol/server-filesystem", "/data"]
```

注意：`npx` 需要网络。要么在镜像里预装，要么把 `stdio-filesystem.yaml`
这种预设打进镜像。容器镜像默认只有 Python，没有 Node。
