# 提示词模板

每个文件都是可以直接贴进 system prompt 的完整文本。带 `---` 分隔的
部分上面是说明、下面是正文。

| 文件 | 用途 | 大致长度 |
|---|---|---|
| `system-minimal.md` | 只说"工具在哪" | ~90 token |
| `system-full.md` | 完整环境说明 + 工作流建议 | ~800 token |
| `search-playbook.md` | 工具多时怎么收敛 | ~400 token |
| `tool-calling.md` | 连续调用的规范与错误处理 | ~500 token |
| `error-recovery.md` | 卡住了怎么办 | ~600 token |
| `skill-discovery.md` | 怎么用 `skills/` | ~350 token |

## 怎么选

- 短任务、工具少 → `system-minimal.md`
- 长任务、工具多 → `system-full.md` + `search-playbook.md`
- 连续调用多个工具 → 加 `tool-calling.md`
- 任务容易卡住 → 加 `error-recovery.md`

## 自动生成

```bash
python -m catamount prompt --config config.yaml
```

这个命令会按当前挂载的实际内容生成提示词（列出实际有哪些工具），
比手贴模板更准。

```bash
python -m catamount prompt --config config.yaml --audit
```

`--audit` 检查提示词里有没有泄漏内部路径（`C:\Users\...`、`/home/...`）
或看起来像 token 的字符串。这个检查写过一次就够——但没写就会在某次
截图里泄漏一次。

## 一条原则

**提示词里不写实现细节。** 不写"这是一个 FUSE 风格的挂载"，
不写"帧是 4096 字节"。模型不需要知道这些，知道越多越容易在错误
的层面推理（"帧是 4096 所以参数不能超过 4096"——错）。

只写：工具在哪、怎么看参数、怎么调、边界是什么。
