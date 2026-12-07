# bench — 基准

## 职责

4 个套件（small / wide / deep / collide），报 build 与 lookup 的
p50 / p90 / p99。

## 关键符号

| 符号 | 作用 |
|---|---|
| `load_suite(name)` | 取一个套件定义 |
| `suite_names()` | `['collide','deep','small','wide']` |
| `run_bench(suite, repeat=)` | 跑单个套件 |
| `run_all(suites=)` | 跑多个 |
| `BenchResult` | `as_dict()` 出 `build_ms` / `lookup{p50,p90,p99}` |

## 用法

```python
from catamount.bench.cases import load_suite, suite_names
from catamount.bench.run import run_bench

for name in suite_names():
    d = run_bench(load_suite(name), repeat=20).as_dict()
    print(name, d["nodes"], f'{d["build_ms"]:.2f}ms',
          f'p50={d["lookup"]["p50"]:.4f}ms')
```

## 不变量

1. **lookup 是 O(1) 字典查表**，应在微秒量级。如果 p99 突然变大，
   说明某处退化成了线性扫描。
2. **build 随节点数增长，lookup 不变** —— 这是分层正确的标志。
3. **`repeat` 是每个测量点的重复次数**，不是套件重复次数。

## 什么时候别用它

- 不要用 bench 数字做绝对性能承诺（机器差异大）。
- 不要在小样本（repeat<10）上读 p99。
- `collide` 套件的节点数故意很少（12），它测的是冲突处理而非规模。
