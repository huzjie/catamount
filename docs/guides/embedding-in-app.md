# 场景指南：在已有应用里进程内挂载

不起独立进程、不开 FUSE，直接在你的 Python 应用里调 catamount 的 API。

## 这件事是谁在什么情况下会遇到

你的服务已经跑在容器里，容器没开 `--cap-add SYS_ADMIN`，FUSE 用不了。
但你想用 catamount 的 catalog + 命名空间那套能力。

## 要解决的具体问题

catamount 的 VFS 层和 FUSE 层是分开的。你可以只用 VFS 层——
它就是个普通的 Python 对象，提供 `ls` / `stat` / `open` / `read` 的等价方法。

这层没有内核依赖，纯 Python，任何环境都能跑。


## 走一遍

三层可选：

1. **VFS 层**（`catamount.vfs.mount`）：纯 Python，返回 `Mount` 对象
2. **FUSE 层**（`catamount abi`）：真正挂到内核，需要 FUSE 或 `--cap-add`
3. **纯 API 层**（`catamount.Catamount`）：最上层的糖，`ls`/`cat`/`exec_tool`

容器里用第 1 或第 3 层。第 3 层最省事。

注意 `Mount.read(fd, count)` 而不是 `Mount.handle_read()`——我一开始记错了 API。


## 关键代码

```python
from catamount import Catamount
from catamount.config import loader

# 进程内挂载，不碰 FUSE
cm = Catamount(loader.load("configs/default.yaml"))

# 读取
entries = cm.ls("/tools")
print(f"{len(entries)} tools")
print(cm.cat("/tools/search_docs/help")[:200])

# 执行工具（走同一套 argv 编译）
out = cm.exec_tool(cm.which("search_docs"), ["--query", "x"])
print(out)

# 做 HTTP 网关：外面套一层 FastAPI/Flask 就能给别的语言用
# (configs/http-gateway.yaml 是现成配置)

```

## 踩坑清单

- **`Mount.read(fd, count)` 不是 `handle_read()`**：低层 API 是 POSIX 形状，
  `handle` 只是个 int。
- **不要在多线程里共享 `Mount` 的 fd**：POSIX fd 语义要求每个线程自己 open。
- **`Catamount` 对象不线程安全**，但底层 `Mount` 的 `read` 是可重入的。
  并发场景每个线程建自己的 `Catamount`，共享同一个 `Mount`。
- **`serve(config, port=)`** 是 HTTP 网关入口，注意 `port` 是关键字参数。


## 下一步

`configs/http-gateway.yaml` 是完整配置；
`examples/14_http_gateway.py` 起了个真实的 HTTP 服务，可以 `curl` 测。
