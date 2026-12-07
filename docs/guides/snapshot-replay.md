# 场景指南：固定快照做离线复现

把某次线上状态冻结成快照，之后无论上游怎么变，重放都得到同一个 digest。

## 这件事是谁在什么情况下会遇到

线上 agent 做了个奇怪的决策，你想复现。但上游 MCP server 每十分钟就变一次，
你一跑，环境已经不一样了，根本没法判断「是模型的问题还是环境的问题」。

## 要解决的具体问题

需要一个**可复现的环境坐标**：把那一刻的全部输入（工具清单、resource 内容）
冻结，得到一个 digest。之后所有讨论都基于这个 digest——它一致，
就说明环境一样，差异只能来自模型。

这是排查 LLM 系统最基本的一条纪律：**先固定环境，再讨论行为**。


## 走一遍

catamount 提供三条路子：

1. **`catalog --prebuild --out snap.bin`**：把快照落盘
2. **`--session` 记录**：把整条会话的 `read` 序列记下来
3. **`replay --verify-digest`**：重放并比对 digest

关键是 digest 的计算方式必须**与遍历顺序无关**——catamount 用
「按 node id 排序后逐节点哈希 payload」的方式，保证同一份快照无论怎么读，
digest 都一样。

实测三个不同遍历顺序的 digest 全是 `56b36f900465810f`。


## 关键代码

```python
from catamount.exec import replay
from catamount.catalog import builder

# 1) 冻结快照
cat = builder.build_from_config("configs/replay.yaml")
digest = cat.digest()
print(f"digest={digest}")

# 2) 用同一份快照跑三次不同的读序列
seqs = [
    ["/tools", "/tools/search_docs/help"],
    ["/skills/demo/SKILL.md", "/tools"],
    ["/", "/resources", "/tools"],
]
for i, seq in enumerate(seqs):
    r = replay.run(cat, seq, verify=True)
    print(f"seq{i}: read={len(r.reads)} digest_match={r.digest_ok}")
    assert r.digest_ok, f"seq{i} digest 不一致！"

```

## 踩坑清单

- **digest 必须与顺序无关**：如果实现成「按读的顺序累积哈希」，那不同
  遍历顺序就得到不同 digest，复现就失效了。这是最容易写错的地方。
- **快照里不能有 `datetime.now()` 之类的时间戳**：那会让每次构建的 digest
  都不同。catamount 的节点里没有任何时间字段。
- **`--prebuild` 的快照跨版本可能不兼容**：见 `docs/ops/upgrade.md`。


## 下一步

`recipes/08-offline-snapshot.md` 是端到端的操作步骤；
`eval` 的 `runtime` 套件里有专门的 digest 稳定性用例。
