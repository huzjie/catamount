
# 脚本

| 脚本 | 用途 |
|---|---|
| `verify_all.sh` | 一键跑 6 步验证（语法 / 导入 / doctor / 配置 / eval / bench） |
| `run_examples.py` | 按顺序跑 examples，报告退出码 |
| `check_configs.py` | 加载 configs/ 下所有 YAML 并校验 |
| `export_snapshot.sh` | 导出挂载结果为静态树 + 校验 digest |

## 为什么用 Python 和 sh 混着

- `verify_all.sh` 是 Bash，因为 CI 里跑、本地也能跑，不需要 Python 环境准备
- `run_examples.py` / `check_configs.py` 是 Python，因为要 subshell 循环、
  要 JSON 输出、要跨平台（Git Bash 里 `find` 的参数与 Linux 不同）

## verify_all.sh

```bash
bash scripts/verify_all.sh
```

退出码 0 = 全绿。CI 里就是跑这个的逻辑（拆成多个 job 并行）。

## check_configs.py

```bash
python scripts/check_configs.py
python scripts/check_configs.py --json
```

比 `for f in configs/*.yaml` 好在：能跨平台、能出 JSON。
