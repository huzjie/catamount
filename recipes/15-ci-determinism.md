# 15 · 在 CI 里拿到确定性结果

**场景**：CI 有时候红有时候绿，红的还不是同一个测试。

## 病因

两个来源：

1. **连了真 MCP server**：网络抖动、上游变更、并发不确定
2. **测试之间有顺序依赖**：前一个测试改了全局状态

## 解法一：全用 fixture

```python
from catamount.testkit import fixture

srv = fixture.FixtureServer(fixture.DEMO_SERVER)
# 这个 server 的全部数据是硬编码常量，响应时间 0，无 IO
```

`FixtureServer` 的 `digest()` 跑一百次都是同一个值。在 CI 里断言这个 digest：

```python
assert srv.digest() == "3f2a..."   # 硬编码的期望值
```

**只要这个断言绿，就说明 fixture 本身没被改坏**，后面的测试失败才有信息量。

## 解法二：固定遍历顺序

catalog 构建的节点顺序必须是确定的。catamount 的保证是：

- 不排序（排序 O(n log n) 且会破坏「边发现边返回」）
- 顺序 = 发现顺序
- 同一份 fixture 两次构建，`node_id` 分配完全一致

所以 `cat.digest()` 稳定。CI 里可以断言 digest。

## 解法三：别在 fixture 里放时间

```python
# 错
{"name": "x", "created": datetime.now().isoformat()}

# 对
{"name": "x", "created": None}
```

任何时间戳都会让 digest 每次不同。catamount 的 `node.mtime` 恒为 `null`
就是这个原因。

## CI 配置

```yaml
- name: test
  run: |
    python -m catamount --config configs/eval.yaml doctor
    python -m catamount --config configs/eval.yaml eval --suite all
    python examples/run_examples.py
    python -m unittest discover -s tests
```

四步全绿才算过。`doctor` 先跑是因为它最快、最能定位环境问题。

## 相关

- `docs/guides/testing-with-fixtures.md`
- `tests/helpers.py`
- `.github/workflows/ci.yml`
