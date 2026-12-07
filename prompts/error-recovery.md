# 错误恢复手册

给"任务卡住了怎么办"的场景。

---

## 先分辨：是环境问题还是任务问题

| 症状 | 环境问题 | 任务问题 |
|---|---|---|
| `ls tools/` 空 | ✅ 挂载失败 / 工具名不含关键词 | |
| `--help` 正常但调用报 `EROFS` | ✅ 你在写只读挂载点 | |
| 调用报 `EACCES` | ✅ 这个资源无权读 | |
| 调用报 `ENOENT` | ✅ 路径不存在 | |
| 调用返回 `status 2` + `invalid_argument` | | ✅ 参数错 |
| 调用成功但结果没用 | | ✅ 工具选错 |

环境问题**换路径**，任务问题**改参数或换工具**。两类问题的动作完全相反，
分错就是纯浪费。

## 环境问题的出路

**`EROFS`（写只读挂载）**

```bash
./tools/x --out=/tmp/x.out       # 改成写 /tmp
```

`EROFS` 不是"重试可能好"，是"这条路不存在"。重试 0 次。

**`EACCES`（存在但无权读）**

跳过这个资源，用 `grep -l` 看还有哪个能读：

```bash
grep -rl "关键词" resources/ 2>/dev/null
```

**`ENOENT`（不存在）**

先确认大小写和前缀：

```bash
ls resources/ | head -50
find resources -name "*关键词*"
```

## 任务问题的出路

**`invalid_argument`**

读 stderr 的 `hint`。改一个参数重试一次。再失败就换工具。

**工具选错**

症状：调用成功，但拿到的内容不是你要的。

回到收敛步骤（见 `search-playbook.md`），重新 grep。别在错的工具上
调参数——那是把错的东西调对，没有意义。

## 三次法则

同一个动作失败 3 次就该换策略。这不是玄学，是经验：

- 第 1 次失败 → 环境抖动，重试合理
- 第 2 次失败 → 大概率是系统性错误，但可能是某个参数
- 第 3 次失败 → 一定是你对这件事的理解错了，改方向

## 记录你试过什么

长任务里一定要留痕：

```bash
echo "tried: fetch_page --url=x → ENOENT" >> /tmp/notes.md
echo "tried: fetch_page --url=https://x → status 2 invalid_argument(url)" >> /tmp/notes.md
```

否则 10 轮之后你会重复试已经失败过的东西。这是长任务最常见的浪费。
