# 运维手册：两台服务器工具重名

> 适用场景：挂上两台 MCP server，都有 `search`，结果只看到 `alpha:search` 和 `beta:search`，裸名 `search` 没了

## 典型症状

```
$ ls /mnt/cm/tools
alpha__search  beta__search  fetch_page  list_api_endpoints
```

用户以为「重名的会被覆盖或者随机留一个」，实际是**全部加前缀，裸名主动消失**。

这是刻意的设计，理由：如果留裸名指向其中一个，那 agent 的调用就是**不确定的**——
第一次解析到 alpha，第二次可能解析到 beta，取决于 catalog 的遍历顺序。
不确定性比多打几个字符糟得多。

`recipes/03-two-servers-same-names.md` 里有完整的心路历程。


## 处置步骤

**第一步：确认碰撞确实发生了**

```bash
python -m catamount --config configs/collision.yaml catalog --collisions
```

输出形如：

```
collision: search
  candidates: alpha:search, beta:search
  resolution: prefix-all
  bare_name: removed
```

`bare_name: removed` 就是「裸名主动删除」的意思。

**第二步：让 agent 用带前缀的名字**

这是**调用方要改的**，不是配置能解决的。提示词里明确写：

> 当工具名带 `__` 前缀（如 `alpha__search`）时，前缀是服务器名，不是工具名的一部分。
> 不存在裸的 `search`。

`prompts/tool-calling.md` 里有现成的措辞。

**第三步：如果你其实希望有个默认**

配置 `tools.collision_policy: prefer-first`——但**不推荐**。它的语义是
「按 server 声明顺序取第一个」，一旦你调换配置里的顺序，行为就变了，而代码里
看不出来。用 `prefix-all` 配合提示词是唯一稳的。


## 命令

```bash
# 看碰撞详情
python -m catamount --config configs/collision.yaml catalog --collisions

# 看最终名字表
python -m catamount --config configs/collision.yaml tools --list

# 实际验证：eval 里的 collision 用例
python -m catamount --config configs/eval.yaml eval --suite core --case collision

# 跑示例：两台冲突服务器
python examples/11_collision_servers.py

```

## 回滚 / 兜底

`collision_policy` 改回 `prefix-all`（默认）。这是无状态改动，
下一次挂载就生效，不需要重建快照层次结构——但**需要 refresh**，
因为节点名是构建时定的。

