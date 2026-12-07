# 场景指南：不连真 server 也能测

用确定性 fixture 服务器，任何测试跑一百次都是一样的结果。

## 这件事是谁在什么情况下会遇到

你的测试连着一台真实的 MCP server，它偶尔超时、接口偶尔变、内容偶尔改。
CI 大概每十次红一次，每次红都不一样的错。团队开始说「那个测试不稳定，忽略它」。

## 要解决的具体问题

需要**确定性**：同样的输入，跑一百次，字节级一样。这样测试失败才有信息量。

MCP server 是不确定的（网络、上游、并发）。那就别连它——
用一个在进程内、纯内存、输出完全确定的 fixture server。


## 走一遍

`catamount/testkit/fixture.py` 里的 `FixtureServer` 就是干这个的：

- 全部数据是硬编码的常量
- 握手/列表/读取的响应时间是 0（不打 `sleep`）
- 支持注入异常（模拟超时、协议错误）
- **同一个 fixture 两次构建的 digest 必然相同**

`testkit/contracts.py` 还有一套「契约测试」：验证任何 server 实现是否
符合 MCP 的最小契约，你自己的 server 也能用它测。


## 关键代码

```python
from catamount.testkit import fixture

# 起一个确定性 server（进程内，无子进程）
srv = fixture.FixtureServer(fixture.DEMO_SERVER)
assert srv.digest() == srv.digest(), "同一 fixture 两次 digest 必须相同"

# 按需注入故障
srv_e = fixture.FixtureServer(fixture.DEMO_SERVER)
srv_e.inject_failure("tools/list", "timeout")
try:
    srv_e.list_tools()
except Exception as e:
    print(f"如期失败: {type(e).__name__}")

# 契约测试：验证你的 server 实现
from catamount.testkit import contracts
report = contracts.audit_runtime_prompt(your_server_instance)
print(f"contracts_present={report['contracts_present']} missing={report['missing']}")

```

## 踩坑清单

- **fixture 里别放 `time.time()`**：任何时间戳都会让 digest 不稳定。
- **别在 fixture 里打 `sleep` 模拟慢**：要测超时就直接注入 `timeout` 异常，
  真 sleep 会让测试慢十倍且偶发。
- **`audit_runtime_prompt` 返回的是 `contracts_present` / `missing`**，
  不是 `present`——这个字段名我一开始写错过。


## 下一步

`tests/helpers.py` 是整个测试套件的共用夹具，96 个测试全部基于它。
读完它就知道怎么写自己的 fixture 了。
