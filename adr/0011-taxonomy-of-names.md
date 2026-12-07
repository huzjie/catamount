# ADR 0011：`tools/` / `resources/` / `skills/` 三段式根目录

- 状态：已采纳
- 日期：2026-12-01
- 依赖：ADR 0001

## 背景

挂载根下放什么，直接决定 agent 的第一眼印象。

## 选项

**A. 按服务器分**：根是 `docs/`、`local/`、`kb/`。

**B. 按类型分**：根是 `tools/`、`resources/`、`skills/`。

**C. 全平铺**：根下直接是工具和文件。

## 决定

选 B。`named: true` 时才变成 A 的形状。

## 理由

agent 的第一问永远是"我能干什么"。按类型分能直接回答：
`ls tools/` 是"能调什么"，`ls resources/` 是"能读什么"。

按服务器分（A）回答的是"数据从哪来"——这是**第二个**问题。而且服务器名
是部署细节，不是任务语义。

全平铺（C）会让 40 个工具和 200 个资源混在一起，`ls` 输出不可读。

B 的代价是同名冲突（两个服务器都有 `search`），用 `<server>:` 前缀解决
（见 ADR 0002）。而且因为前缀只在真撞名时加，多数情况下路径是干净的。

## 代价

1. **需要处理前缀**。已经解决，但有实现复杂度。
2. **跨服务器的"同一个概念"会被分散**。比如 docs 服务器的 `search` 和
   local 服务器的 `search` 是两个文件。但这是**事实**——它们确实是两个
   不同的工具，合并显示才是说谎。

## 怎么验证

```bash
python -m catamount ls --config config.yaml /
# ['resources', 'skills', 'tools']

python -m catamount eval --suite smoke
# ✅ root_shape   根目录 = ['resources', 'skills', 'tools']
```

空目录不出现（`no_empty_dirs`）：只有资源的服务器不该有空的 `tools/`，
否则 agent 会以为"工具没加载出来"而去排查一个不存在的问题。
