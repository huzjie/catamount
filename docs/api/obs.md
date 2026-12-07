# obs — 可观测性

## 职责

提示词审计、trace 环形缓冲、服务器探测、HTTP 控制面、纯文本浏览。

## 关键符号

| 符号 | 作用 |
|---|---|
| `render_runtime_prompt()` | 渲染运行时提示词 |
| `audit_runtime_prompt(text) -> dict` | 契约审计 |
| `word_budget_report(text)` | 词数预算 |
| `CONTRACTS` / `BUDGET_WORDS` | 契约表 / 预算 |
| `Tracer` / trace 环形缓冲 | 512 条 |
| `probe` | 探测服务器原始返回 |
| `serve(config, host=, port=, once=)` | HTTP 控制面 |
| `Handler.mount` | 控制面共享的挂载点 |

## 用法

```python
from catamount.obs.prompt_audit import (
    render_runtime_prompt, audit_runtime_prompt, CONTRACTS,
)

text = render_runtime_prompt()
report = audit_runtime_prompt(text)
print(report["contracts_present"], "/", report["contracts_total"])
print(report["missing"])       # 缺失的契约 label 列表
print(report["verdict"])       # 'runtime' 或 'draft'

from catamount.obs.http import serve
serve(config, port=8765)       # GET /health /v1/spec /v1/search /metrics
```

## 不变量

1. **审计检的是"该说的没说"**，不是"说错了"。语义正确性还得人看。
2. **`CONTRACTS` 与实现必须同步**。实现加了一条边界（比如新的 errno），
   就要在 `CONTRACTS` 里加一条。
3. **HTTP 控制面无认证**。不要暴露到公网。
4. **`/health` 必须一直可用**。Dockerfile 的 HEALTHCHECK、K8s 三个
   probe、Compose healthcheck 都指着它。

## 什么时候别用它

- 不要用 HTTP 控制面做生产 API（没有认证、没有限流、线程模型简单）。
- 不要把 `Tracer` 当持久化日志（它是内存环形缓冲，512 条后覆盖）。
- 不要用 `probe` 做压测（它是诊断工具，串行）。
