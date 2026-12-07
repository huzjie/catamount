# ADR 0010：用自带 eval runner，不用 pytest

- 状态：已采纳
- 日期：2026-12-01

## 背景

项目需要验证 10 类行为（VFS 语义、命名空间、帧协议、只读、执行状态码）。

## 选项

**A. pytest**：成熟、生态好、`assert` 重写带来好报错。

**B. 自带 eval runner**：10 个任务函数返回 `(ok, detail)`，3 种报告格式。

## 决定

选 B。

## 理由

1. **和零依赖一致**（ADR 0009）。
2. **评测报告是产品的一部分**。`eval --format markdown` 的输出可以直接
   贴进 PR 或者 Hub 条目。pytest 的输出是给开发者看的，不是给读者看的。
3. **任务可以带语义化的 detail 字符串**。`collision` 任务失败时输出
   `tools = [...](both_prefixed=False no_bare=True ...)`——直接告诉你
   哪一条断言红了。pytest 也能做到，但要写更多 assert message。

## 代价

1. **没有 fixture 生态**。每次都要自己 `_mount(...)`。可以接受，
   因为只有一个辅助函数。
2. **没有 `--lf` / `-k` 这类便利**。用 `--suite` 和任务名筛选代替。
3. **断言失败不会自动探查中间值**。所以每个任务必须自己拼一个有信息量的
   detail 字符串。这是纪律，不是工具保证。

## 怎么验证

```bash
python -m catamount eval --suite core
python -m catamount eval --suite core --format markdown
```

## 一个教训

自带 runner 的风险是"写得太松"。`collision` 任务曾经假绿——断言里
包含一个从第一天起就不可能成立的条件（`docs:search` 存在，但 docs
fixture 里没有 `search`），因为还并列了别的条件，看起来像"部分通过"。

**判据**：测试如果从第一天起就不可能通过，它就是装饰品。写断言前先
手算期望值；跑出来对不上时先怀疑断言，而不是先怀疑实现。
