# 实现笔记：`catamount/catalog/`

## 职责

把多台 server 的能力汇总成一棵不可变的节点树，同时记账（预算），并支持 refresh 与分页。

## 关键文件

| 文件 | 内容 |
|---|---|
| `nodes.py` | `Node` 数据结构、node id 分配、digest 计算 |
| `budget.py` | `Ledger`，边发现边记，超限即停 |
| `builder.py` | 树构建主循环（BFS，非递归） |
| `paginate.py` | cursor 分页 |
| `refresh.py` | 新快照 + 旧快照对账（尽量保 node id） |

## 数据流

```
builder.build(config)
  for server in config.servers:            # 串行，保顺序
    ledger.charge_dir(server)              # 父目录也计一次
    for tool in client.list_tools():
      ledger.charge_node(tool)             # 超限就 BudgetExceeded
      emit node
    for res in client.list_resources():
      emit node
      if res.is_dir: recurse                # 用栈，不用递归
```

`digest` = 按 node_id 排序后逐节点哈希 payload。**没有时间戳**，
所以同一输入两次构建 digest 相同。

## 不变量

1. **不可变**：构建完成后节点树不再修改。refresh = 建新的，替换引用。
2. **node id 单调**：按发现顺序分配，从 1 开始。
3. **digest 与遍历顺序无关**：靠「排序后再哈希」保证。
4. **预算在超限那一刻停**：不留缓冲区，不给「可能多一点点」的余地。
5. **`mtime` 恒为 `null`**：任何时间戳都会破坏 digest 稳定性。

## 踩过的坑

**递归会爆栈**

早期用递归展开 resources 树，深 30 层的 fixture 直接 `RecursionError`。
改成显式栈。

**父目录也计一次的结果**

十万个文件 + 一万个目录 = 十一万节点，不是十万。算预算时容易漏，
导致「明明只放了 26 万个文件却超了 262144」的困惑。

**refresh 保 node id 是 O(n) 代价**

`refresh --no-id-preserve` 能跳过对账，但会让 `digest` 变化（node id 变了）。
只在「消费方不关心 id 稳定性」时用。

**分页不能用 offset**

`ls_page(limit, offset)` 看起来自然，但每次调用都要从头扫到 offset。
十万条目录翻到最后一页是 O(n²)。改成 cursor（记住上一个 node id）就是 O(n)。

## 接着读

`docs/api/catalog.md` 是 API 层；
`docs/ops/budget-exceeded.md` 讲撞上预算怎么办；
`docs/ops/memory-growth.md` 讲节点表占多少内存。
