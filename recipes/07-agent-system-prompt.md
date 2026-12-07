
# 配方 07：给 agent 写提示词

## 场景

挂载好了，现在要告诉 agent 怎么用。

## 最小版（~90 token）

```markdown
你的工具在 `tools/` 目录下，每个工具是一个可执行文件。
- `ls tools/` 看有哪些
- `./tools/<name> --help` 看参数
- `./tools/<name> --arg=value` 调用

资源在 `resources/` 下，只读，用 `cat` / `grep` 读。
挂载点只读，需要写文件用 `/tmp`。
```

## 自动生成

```bash
python -m catamount prompt --config config.yaml
```

这个命令按**当前挂载的实际内容**生成提示词（列出真实有哪些工具），
比手贴模板准。加 `--audit` 检查泄漏：

```bash
python -m catamount prompt --config config.yaml --audit
```

## 审计验什么

```bash
python examples/11_prompt_gen.py
```

```
=== 契约审计 ===
命中 5/5 条约定
verdict = runtime
缺失 0 条 ✔

CONTRACTS 共 5 条：
  tools        工具是什么
  timeout      超时归谁
  memory       历史在哪
  meter        花了多少钱
  done         什么时候算完
```

`CONTRACTS` 是"实现里有、提示词也必须说"的清单。缺一条意味着模型
会靠猜——然后在边界上撞墙。

## 为什么这么短

**提示词里不写实现细节**。

| 写 | 不写 |
|---|---|
| 工具在 `tools/` 下 | 这是 FUSE 风格的挂载 |
| 参数上限 8 MiB | 帧是 4096 字节 |
| 只读，写会 EROFS | 有 4 个 ioctl：APPEND/RUN/NEXT |

原因：模型知道越多实现细节，越容易在**错误的层面**推理。它可能推出
"帧是 4096 字节所以参数不能超过 4096"——一个听起来合理但完全错的结论。

只写：在哪、怎么看、怎么调、边界是什么。

## 边界

- 工具数 > 50 时，提示词里不要罗列工具名，让 agent 自己 `ls`。
- 中文/英文混写没问题，但同一份提示词里选一种，别来回切。
- `--audit` 检不出"提示词写错了"，只检得出"该说的没说"。语义正确性
  还是得人看。
