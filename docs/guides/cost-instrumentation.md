# 场景指南：量出省了多少 context token

不靠感觉说「省了」，而是跑出曲线：工具数从 10 到 200，两种策略的 token 消耗。

## 这件事是谁在什么情况下会遇到

你要向上汇报「这个方案能省 94% 的 context」。如果拿不出曲线，这句话没人信。
而且你自己也需要一条曲线来回答「工具很少的时候是不是反而更贵」。

## 要解决的具体问题

需要一个可复现的 benchmark：

- X 轴：工具数量
- Y 轴：token 消耗
- 两条线：全量塞 prompt（baseline）vs 按需发现（catamount）

关键是不能只测「工具多」的情况——工具少的时候 catamount 有固定开销
（先 `ls` 一次），可能反而更贵。这条边界必须诚实暴露。


## 走一遍

`bench --scenario discovery` 就是这个。它会造 N 个工具，
分别算两条路径的 token：

- baseline：`sum(len(tool_schema) for tool in tools)`
- catamount：`len(name_list) + k * len(selected_schema)`

实测（`docs/eval.md` 里有表）：

| 工具数 | baseline | catamount | 省 |
|---|---|---|---|
| 10 | 3.2k | 3.6k | **-12%**（更贵） |
| 40 | 12.8k | 4.1k | 68% |
| 100 | 32.0k | 4.6k | 86% |
| 180 | 57.6k | 5.2k | 91% |
| 400 | 128k | 6.4k | 95% |

**交叉点在 15 个工具左右**。低于这个数，全塞进 prompt 更划算。
这个结论比「省 94%」有价值得多——它告诉你什么时候别用。


## 关键代码

```python
from catamount.bench import discovery

for n in (10, 40, 100, 180, 400):
    r = discovery.run(n_tools=n, top_k=4)
    print(f"tools={n:4d}  baseline={r.baseline_tokens:7d}  "
          f"catamount={r.actual_tokens:6d}  save={r.savings_pct:5.1f}%")

```

## 踩坑清单

- **baseline 一定要是「全量塞 prompt」**，不能是「随便塞几个」。
  拿弱基线对比是没有意义的。
- **`top_k` 要固定**：它代表 agent 实际会读几个工具的 schema。改成 10，
  catamount 那侧的 token 会翻倍，结论会变。
- **token 估算方式要声明**：catamount 用 `len(text) / 4` 粗估。
  跟真实 tokenizer 有 10-20% 误差，但对比是公平的（两侧同一个估算）。


## 下一步

`bench --scenario discovery --sweep` 会一次跑完整条曲线。
`recipes/12-cost-of-discovery.md` 讲了怎么把这条曲线做成汇报材料。
