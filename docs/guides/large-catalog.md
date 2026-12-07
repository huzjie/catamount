# 场景指南：十万级节点的组织方式

节点一多，`ls` 一屏刷不完，agent 也找不到东西。要在「扁平」和「深树」之间找平衡。

## 这件事是谁在什么情况下会遇到

工具和文档加起来十几万条。全放 `/tools/` 一个目录下，`ls` 返回十几万行，
    agent 一次性吃进去就爆了。但分太深，agent 要走七八层才能到，每层都是一次 IO。

## 要解决的具体问题

目录布局决定了发现成本。太扁 → 单次 `ls` 太大；太深 → 层数太多。

正确的做法是**两层**：一层按来源/类别分（10-30 个桶），一层是具体条目。
这是人找文件时的直觉，也是 agent 最容易走对的形状。


## 走一遍

catamount 的默认布局已经是两层的：

```
/
├── tools/                 # 扁平的，因为工具本来就少
├── skills/<name>/         # 两层：技能名 → 里面的文件
├── resources/<kind>/<id>/ # 两层：resource 类型 → 具体 resource
└── servers/<name>/        # 两层：server 名 → 它的原始视图
```

如果 `tools/` 真的到十万级，用 `configs/named-mount.yaml` 分片，
或者接受「用 `--filter` 前缀筛」而不是全量 `ls`。

关键数字（`bench --scenario large`）：10 万节点时，
完整构建约 4.2s，单次随机 lookup p50 约 0.008ms。
**构建是慢的，查询是快的**——这就是为什么要 `--prebuild`。


## 关键代码

```python
from catamount.bench import large

r = large.run(n_nodes=100_000)
print(f"nodes={r.nodes}  build={r.build_ms:.0f}ms  "
      f"lookup_p50={r.lookup_p50_ms:.4f}ms  mem={r.rss_mb:.0f}MB")

# 分页读：别一次 ls 十万条
page = cm.ls_page("/tools", limit=100, cursor=None)
print(f"{len(page.items)} of {page.total}, next={page.cursor}")

# 前缀筛：比全量 ls 便宜得多
hits = cm.find("/tools", prefix="search")
print(hits)

```

## 踩坑清单

- **`ls` 有分页**：`catalog/paginate.py` 实现了 cursor 分页，
  默认 `limit=1000`。十万节点的目录一定要分页。
- **别在构建时排序**：排序是 O(n log n)，而且会让「边发现边返回」失效。
  catamount 不排序，顺序是发现顺序（确定但无意义）。
- **节点数包含父目录**：十万个文件 + 一万个目录 = 十一万节点。
  算预算时容易漏。


## 下一步

`docs/eval.md` 有完整的规模-耗时表；`bench --scenario large`
可以自己跑一遍。真上十万级前，先读 `docs/ops/memory-growth.md`。
