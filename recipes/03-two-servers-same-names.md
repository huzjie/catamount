
# 配方 03：两个服务器有同名工具

## 场景

`docs` 服务器和 `local` 服务器都有 `search`。直接合并会有一个被覆盖，
而且**不报错**——这是最难查的一类问题。

## 配置

```yaml
# configs/collision.yaml
catalog:
  max_nodes: 4096
  max_bytes: 4194304
naming:
  collision_prefix: true       # 关键：撞名的两侧都加前缀
server:
  - name: docs
    transport: memory
    fixture: docs
  - name: local
    transport: memory
    fixture: local
```

## 命令

```bash
python -m catamount mount --config configs/collision.yaml
python -m catamount ls --config configs/collision.yaml tools
```

## 期望输出

```
['.', '..', 'docs:search_docs', 'fetch_page', 'local:search', 'list_api_endpoints']
```

注意：`fetch_page` 没有前缀（服务器内唯一），`local:search` 也没有
`docs:` 兄弟（docs 那边没有叫 `search` 的工具）。

## 为什么

**两侧都加前缀，不能只给后挂的加**。

只给后挂的加前缀 ≈ "先挂的服务器抢到了裸名字"。后果：

```yaml
servers: [docs, local]   # → tools/search 属于 docs
servers: [local, docs]   # → tools/search 属于 local
```

挂载顺序变了，导出结果就变了。任何依赖顺序的配置都是定时炸弹。

真正撞名的样子（两个服务器都有 `search`）：

```
['.', '..', 'alpha:search', 'beta:search', 'fetch_page', 'search_docs']
```

`search` 这个裸名**不存在**。这是判据：如果裸名幸存，说明有覆盖。

## 验证

```bash
python -m catamount eval --suite naming
# ✅ collision  tools = ['alpha:search','beta:search','fetch_page',...]
```

## 边界

- `named: true`（按服务器分目录）时不需要前缀，因为路径天然隔离：
  `~server-docs/tools/search` 与 `~server-local/tools/search`。
- 冒号在某些 shell 里有特殊含义。如果导出成真实文件树后要在 shell 里
  用，记得加引号：`./tools/'alpha:search'`。
