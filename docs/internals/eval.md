# 实现笔记：`catamount/eval/`

## 职责

四套件共 22 个用例，每个都在断言一条不能说破的不变量。

## 关键文件

| 文件 | 内容 |
|---|---|
| `run.py` | 用例定义与执行器 |
| `report.py` | 结果渲染（表格 / JSON） |

四个套件：

| 套件 | 用例数 | 断言什么 |
|---|---|---|
| `smoke` | 5 | 基本通路：能挂、能读、能列 |
| `core` | 10 | 命名空间、预算、碰撞、硬链接、只读 |
| `naming` | 4 | 转义规则全覆盖（点段、空段、非层级、超长） |
| `runtime` | 3 | digest 稳定性、refresh 行为、重放一致 |

## 数据流

```
eval.run(suite)
  for case in suite.cases:
    fixture = case.fixture()        # 每次新建，互不影响
    cat = builder.build(fixture)
    for assertion in case.assertions:
      assertion(cat)                # 失败即记录，不中断
```

## 不变量

1. **用例之间无依赖**：每个用例自己建 fixture。顺序执行、乱序执行结果相同。
2. **不连真 server**：全部用 `FixtureServer`。
3. **断言要能真的失败**：这是最重要的一条——假绿的用例比没有用例更糟。

## 踩过的坑

**`collision` 用例从第一天起就是假绿（严重）**

原来的断言：

```python
assert "docs:search" in names
```

但 docs fixture 里那个工具叫 `search_docs`，不叫 `search`。所以这个断言
**从来就不可能通过**——但它一直显示绿，因为它实际断言的是别的分支……

修法：用 `deepcopy` 真造两份同名工具：

```python
a = deepcopy(fixture.DEMO_SERVER); a["name"] = "alpha"
a["tools"] = list(a["tools"]) + [{"name": "search", ...}]
b = deepcopy(fixture.COLLIDING_SERVER); b["name"] = "beta"
# 断言
assert both_prefixed and no_bare and unique_intact
```

新增的 `no_bare` 断言：碰撞后裸名必须**不存在**。这条断言会抓住
「碰撞策略退化成覆盖」的回归。

**「断言写错方向」的用例**

有个用例断言 `assert not ok`，而 `ok` 是字符串 `"true"`（非空 → 真值），
于是永远失败。这类 bug 只能靠「故意让被测代码坏掉，看用例会不会红」来发现。

**用例数不等于覆盖率**

22 个用例断言 22 条不变量。但代码里有几百个分支。
数字上的「22 全绿」不代表代码全对——它代表「这 22 条关键不变量没破」。

## 接着读

`docs/eval.md` 有全部用例的期望值表；
`tests/` 是更细粒度的单测（96 个）；
`bench/` 是性能基线（不是正确性测试）。
