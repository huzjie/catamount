# 场景指南：多台 MCP server 联邦成一个命名空间

三台 server 各自有 tools/resources，挂成一个目录树，工具重名自动加前缀。

## 这件事是谁在什么情况下会遇到

团队里每台 MCP server 是不同人维护的：一个管内部 API、一个管文档检索、
一个管代码仓库。agent 要同时用它们。让 agent 记三个地址三套协议是不现实的。

## 要解决的具体问题

需要一个统一入口，但要满足：

- 重名工具不能静默覆盖（那会让调用不确定）
- 单台 server 挂了不能拖垮整体
- 能看出某个工具到底来自哪台 server


## 走一遍

catamount 的解法：

1. 所有 server 的 tools 汇到 `/tools/` 下
2. 重名的**全部**加 `servername__` 前缀，裸名主动删除
3. 每台 server 的节点仍能通过 `/servers/<name>/` 回溯
4. 不可达的 server 跳过，记进 `skipped_servers`

验证：

```bash
python -m catamount --config configs/collision.yaml catalog --collisions
python -m catamount --config configs/collision.yaml tools --list
```

`recipes/03-two-servers-same-names.md` 有完整决策过程。


## 关键代码

```python
from catamount import Catamount
from catamount.config import loader

cm = Catamount(loader.load("configs/collision.yaml"))

names = sorted(cm.ls("/tools"))
print(names)
# ['alpha__search', 'beta__search', 'fetch_page', 'list_api_endpoints', 'search_docs']

# 断言：裸名 search 不存在
assert "search" not in names, "碰撞后不应保留裸名"
assert "alpha__search" in names and "beta__search" in names

# 溯源：这个工具来自哪台 server
print(cm.cat("/servers/alpha/meta.json"))

```

## 踩坑清单

- **`__` 双下划线**是分隔符（单下划线在工具名里太常见，会误切）。
  提示词里要交代清楚。
- **`prefer-first` 策略看着方便，实际危险**：它依赖配置顺序，
  改配置顺序就改行为，代码里看不出来。
- **一台 server 提供 0 个工具**是合法的，不要当错误。


## 下一步

`docs/ops/naming-collision.md` 是运维侧；`configs/named-mount.yaml`
示范了另一种做法——不联邦，而是每个 server 单独挂一个点。
