# catalog — 发现与合并

## 职责

把多台 MCP 服务器发现的结果合并成一个 Catalog，并用一本预算账
边发现边记账。

## 关键符号

| 符号 | 作用 |
|---|---|
| `build_catalog(specs, handler_factory=)` | 多服务器合并 |
| `discover(client, name=, ledger=)` | 单服务器发现 |
| `Catalog` | 节点容器，`freeze()` 后不可变 |
| `Catalog.tools_of(server)` / `resources_of` | 按服务器取 |
| `Catalog.all_nodes()` / `servers()` | 全量 |
| `Budget(limit, label)` | 单项账 |
| `BudgetLedger` | 节点 + 字节两份账 |
| `drain(fetch_page)` | 翻页收干 |
| `Cache` / `Subscription` | LRU + TTL / 订阅 |

## 用法

```python
from catamount.catalog.builder import build_catalog

cat = build_catalog(specs, handler_factory=factory)
print(cat.servers())                  # ['docs']
print(len(cat.all_nodes()))           # 7
for node in cat.tools_of("docs"):
    meta = node.payload["tool"]       # ← 工具定义在 payload 里
    print(node.name, meta["description"])

ledger = cat.ledger
print(ledger.as_dict()["prefix_amplification"])
```

## 不变量

1. **边发现边记账**。超限在发现过程中就抛，不等发现完。
2. **估算刻意偏大**。父目录也计一次，因为多个资源共享前缀。
   宁可提前 `CatalogOverflow`，不要 OOM。
3. **`tools_of` 返回 `Node`**，不是 dict。工具定义在 `node.payload["tool"]`。
4. **`resources/list` 只有元数据**。`discover` 会额外 `read_resource`
   取字节；失败标 `forbidden`（`EACCES`）而不是从 `ls` 删掉。
5. **`freeze()` 之后不可变**。

## 什么时候别用它

- 不要让 `Catalog` 承担"查询语言"的职责。它是容器，不是数据库。
- 不要在 catalog 里做路径计算——那是 `namespace` 的事。
- 不要用 `Catalog` 做增量更新。要更新就重新 `build_catalog`。
