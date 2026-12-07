
# 配方 12：量化"省了多少 token"

## 场景

要向别人证明这个项目的价值。需要数字，不是说法。

## 方法一：直接量 schema 体积

```bash
python -c "
import json, sys
sys.path.insert(0, '.')
from catamount.catalog.builder import build_catalog
from catamount.data import fixtures
from catamount.testkit.server import FixtureServer

def f(spec):
    return FixtureServer(fixtures.get(spec.get('fixture','docs'))).handle

cat = build_catalog([{'name':'docs','transport':'memory','fixture':'docs'}], handler_factory=f)
schemas = [n.payload['tool'] for n in cat.tools_of('docs')]
blob = json.dumps(schemas, ensure_ascii=False)
print('工具数:', len(schemas))
print('schema JSON:', len(blob), '字节')
print('粗估 token:', len(blob)//3)
"
```

## 期望输出（docs fixture）

```
工具数: 3
schema JSON: 1xxx 字节
粗估 token: 4xx
```

真实服务器（200 工具）会到 40 万字节 / 13 万 token 量级。

## 方法二：量 `ls` 的输出

```bash
python -m catamount ls --config config.yaml tools | wc -c
python -m catamount cat --config config.yaml tools/fetch_page --help | wc -c
```

对比：

| 做法 | 字节数 | 何时付出 |
|---|---|---|
| 全量 schema 注入 | ~400 KB | 每轮 |
| `ls tools/` | ~2 KB | 一次 |
| `--help` 单个工具 | ~1 KB | 按需 |

## 计算

```
省下的 = 全量 schema × 轮数 − (ls + k × help) × 查询次数
```

举例：200 工具、40 轮对话、每轮查 3 个工具：

```
注入方案：400 KB × 40 = 16000 KB
文件方案：(2 + 3×1) KB × 40 = 200 KB
省 98.75%
```

## 为什么必须写"粗估"

`len(blob)//3` 对中文 JSON 偏差很大（中文 1 字 ≈ 1-2 token，英文
1 token ≈ 4 字节）。要精确就上真的 tokenizer。

**但不要为了精确而编数字**。文档里写"98.75%"必须能由某个命令复现，
否则下个版本一定对不上。这条是本项目的纪律。

## 边界

- 这个数字只对"工具多、用得少"的服务器成立。3 个工具的服务器，
  注入反而更快（少一次文件系统往返）。
- 轮数越多，文件方案优势越大。单轮任务（问一句就答）用注入更好。
