# cli — 命令行

## 职责

18 个子命令。`--config` 是**顶层参数**，要放在子命令之前。

## 关键符号

| 子命令 | 作用 |
|---|---|
| `version` | 打印版本 |
| `init` | 生成默认配置 |
| `config` | 打印/校验（`--validate` 只报一行结论） |
| `mount` | 发现并可选导出（`--dry-run`） |
| `ls` / `cat` / `search` | 浏览 |
| `tool-run` / `search-run` | 执行 |
| `prompt` | 打印提示词（`--audit`） |
| `manifest` | 完整挂载清单 |
| `bench` | 4 套基准 |
| `doctor` | 10 项自检 |
| `serve` | HTTP 控制面 |
| `stats` | 挂载统计 |
| `replay` | 回放并比对 digest |
| `probe` | 探测服务器 |
| `abi` | 帧协议诊断 |
| `export` | 导出文件树 |
| `eval` | 评测 |

## 用法

```python
# 正确：--config 在子命令之前
python -m catamount --config configs/collision.yaml config --validate

# 错误：会被报 unrecognized arguments
# python -m catamount config --config configs/collision.yaml

python -m catamount doctor --config config.yaml
python -m catamount eval --suite core --format markdown
python -m catamount export --config config.yaml --out ./tree --verify
```

## 不变量

1. **`--config` 是顶层参数**。argparse 的顶层 optional 必须在子命令前。
2. **`--validate` 只输出一行**，适合脚本批量跑（13 个预设不刷满屏）。
3. **退出码**：0 = 成功，1 = 校验/评测失败，2 = 参数错误。
4. **`doctor` 的 10 项**：version / codec / roundtrip / frame / ioctl /
   tool script / config / mount / budget / tmp。

## 什么时候别用它

- 不要在脚本里解析 `--json` 之外的文本输出（格式可能变）。
- 不要把 `serve` 当前台长期服务用（没有守护化，用 systemd / K8s）。
- `abi` 子命令的位置参数叫 `arg_cmd`（避开顶层 `cmd` 的 dest 冲突）。
