# ADR 0009：零依赖，手写 mini-YAML 与 HTTP 服务器

- 状态：已采纳
- 日期：2026-12-01

## 背景

常规做法是 `pyyaml` + `flask`（或 `fastapi`）。这两个都是高质量库。

## 选项

**A. 正常用依赖**：`pyyaml` + `flask`。

**B. 零依赖**：手写 YAML 子集解析 + 标准库 `http.server`。

## 决定

选 B。

## 理由

1. **挂载点要跑在 agent 沙箱里**。多一个依赖多一个"装不上"的理由，
   而且这些沙箱经常没有网络。
2. **依赖会让排查变复杂**。"这个 bug 在我这还是在库里"是日常问题。
3. **需要的东西很少**：JSON-RPC 是 200 行；YAML 只用到一个子集；
   `http.server` + `ThreadingMixIn` 够用。

## 代价（真实的）

1. **mini-YAML 会解析失败**。这一版踩了四五次，最坑的是顶层
   `servers:` 后跟 `- name: docs` 的形状（列表归属问题）。最终修法是：
   顶格 section 分支设 `last_key`；`_list_holder` 支持"空 dict 就地换成
   list"；`apply_defaults` 容错"servers 是 dict 时取第一个 list 值"。
2. **标准库 HTTP 服务器不是生产级**。没有 keep-alive 优化、没有
   HTTP/2、并发靠线程。定位是"控制面 / 调试用"，不是对外服务。
3. **YAML 的边界行为可能与 `pyyaml` 不同**。多行字符串、锚点、
   复杂嵌套都**不支持**。文档里明确写了"只支持本项目用到的子集"。

## 怎么验证

```bash
python -m catamount config --config config.yaml     # 校验 + 打印
python -m catamount serve --config config.yaml --port 8765
curl localhost:8765/health
```

`doctor` 的 `config` 项会加载 `config.yaml` 并报 OK/FAIL。

## 如果将来要放开

把 `config/loader.py` 换成一个 adapter 层，检测到装了 `pyyaml` 就用它，
否则走 mini-YAML。这样既保留零依赖的默认行为，又允许需要完整 YAML 的
用户升级。**但目前不做**——没有被真实需求驱动。
