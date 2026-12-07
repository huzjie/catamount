# 技能发现

`skills/` 下每个 `<name>/SKILL.md` 是一份"怎么用这套工具"的说明。

---

## 先看目录

```bash
ls skills/
```

## 看 frontmatter

每个 `SKILL.md` 顶部有 YAML frontmatter：

```markdown
---
name: web-research
description: 网页抓取 + 正文提取 + 摘要的标准流程
version: 0.3
---

# 正文...
```

`description` 是最强的检索信号。按它 grep：

```bash
grep -l "抓取\|fetch" skills/*/SKILL.md
```

## 读全文再动手

技能文件通常包含：

1. **标准流程**（1→2→3 步）
2. **参数约定**（哪个工具配哪个参数）
3. **常见错误**（作者踩过的坑）

第 3 条最有价值。它省掉的是你已经准备踩的那些坑。

## 技能 vs 工具

| | 工具 | 技能 |
|---|---|---|
| 是 | 一次调用 | 一个流程 |
| 位置 | `tools/` | `skills/` |
| 什么时候看 | 要调用时看 `--help` | 要规划时先读 |
| 粒度 | 函数 | 方法论 |

如果任务是"做一件事"，先看技能；如果是"调一次"，看工具。

## 没有技能怎么办

`ls skills/` 空说明这个挂载点没有附带方法论。那就是纯探索：
按 `search-playbook.md` 从工具名收敛。

---

## 反模式

**只看 frontmatter 不看正文。** frontmatter 是"这技能干什么"，
正文是"怎么做"。只读 frontmatter 等于看了目录就动手。

**跳过"常见错误"段。** 那一段是作者的实战笔记，通常比正文更省时间。
