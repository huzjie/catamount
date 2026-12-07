
# 部署

三种形态，按用途选：

| 形态 | 用途 | 命令 |
|---|---|---|
| Docker | 本地跑一个带 HTTP 控制面的实例 | `docker compose up --build` |
| Kustomize | 简单 K8s 部署 | `kubectl apply -k deploy/k8s/` |
| Helm | 可参数化的 K8s 部署 | `helm install cm deploy/helm/catamount` |

## Docker

```bash
docker build -t catamount:1.0.0 .
docker run --rm -p 8765:8765 catamount:1.0.0
curl localhost:8765/health
```

镜像里的 CMD 是 `serve --config configs/http-gateway.yaml`，所以直接起
就能访问 HTTP 控制面。要跑别的子命令：

```bash
docker run --rm catamount:1.0.0 doctor --config config.yaml
docker run --rm catamount:1.0.0 eval --suite core
docker run --rm -v "$PWD/mnt:/app/mnt" catamount:1.0.0 export --config config.yaml --out /app/mnt
```

## Compose

```bash
docker compose up --build
curl localhost:8765/health
docker compose down
```

## Kustomize

```bash
kubectl apply -k deploy/k8s/
kubectl -n catamount port-forward svc/catamount 8765:8765
curl localhost:8765/health
```

## Helm

```bash
helm install cm deploy/helm/catamount --namespace catamount --create-namespace
helm test cm -n catamount       # 有 test 钩子的话
helm upgrade cm deploy/helm/catamount -f my-values.yaml
helm uninstall cm -n catamount
```

改挂载内容：编辑 `values.yaml` 的 `config.servers`，`helm upgrade`。

## 三个部署共有的注意事项

1. **`/health` 必须真的存在**。它是 `obs/http.py` 里的端点，同时被
   Dockerfile 的 HEALTHCHECK、K8s 的三个 probe、Compose 的 healthcheck
   用到。改端点名要同时改这四处。

2. **镜像里没有 Node**。如果配的是 `stdio` transport 且 `command: npx`，
   容器里跑不起来。要么预装 Node（改 Dockerfile），要么用 `memory`
   transport / 打包好的 Python 服务器。

3. **`readOnlyRootFilesystem: true`** 要求 `/tmp` 是 `emptyDir`。
   catamount 自己写 `/tmp`（工具输出、replay 临时文件），别把根设成只读
   又忘了挂 `/tmp`——报错是 `EROFS`，看起来像挂载器自己的 bug。
