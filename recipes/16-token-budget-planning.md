# 16 · Token 预算怎么算

**场景**：要决定「值不值得上 catamount」，需要先算出 token 账。

## 两个数

- **baseline**：把所有工具 schema 塞进 system prompt 的 token 数
- **actual**：catamount 路径的 token 数

## baseline 怎么算

```
baseline = Σ (每个工具 schema 的 token)
```

一个中等复杂度的工具 schema 约 **320 token**（名字 + 描述 + JSON Schema 入参）。
180 个工具 ≈ 57.6k token。

## actual 怎么算

```
actual = 名字列表 + k × 单工具 schema
```

- 名字列表：180 个名字 × 约 11 token = **2.0k**
- `k`：agent 一次任务实际会读几个工具的 help。经验值 **4**
- 4 × 320 = **1.3k**

`actual ≈ 3.3k`

## 交叉点

```
名字列表成本 = 工具数 × 11
baseline     = 工具数 × 320
节省量 = 工具数 × (320 - 11) - k × 320
```

令节省量 = 0：

```
n × 309 = 4 × 320 = 1280
n ≈ 4.1
```

理论上 4 个工具就划算了。**但实测交叉点在 15 左右**，因为还有固定开销：
一次 `ls` 系统调用的往返、agent 判断「该读哪个」的推理 token。

所以工程结论：**工具少于 15 个，全塞进 prompt；超过 40 个，catamount 明显划算；
15-40 之间看情况。**

## 自己算一遍

```bash
python -m catamount --config configs/bench.yaml bench --scenario discovery --sweep
```

会打出 10/40/100/180/400 五档的对比表。

## 别忘了 latency

token 省了，但多了一次 `ls` 的往返（约 5-20ms 本机）。
如果任务是延迟敏感的单轮问答，这点延迟也可能不能接受。
trade-off 要说清楚，别只报 token 数字。

## 相关

- `docs/guides/cost-instrumentation.md`
- `docs/eval.md`
- `bench/discovery.py`
