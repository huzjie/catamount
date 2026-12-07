
# 配方 09：CI 里跑最小健康检查

## 场景

每次 PR 都要验"没坏"，但不想跑全套（慢）。

## 命令

```bash
# 30 秒级的四步
python -m compileall -q catamount
python -m catamount doctor --config config.yaml
python -m catamount eval --suite smoke
python scripts/check_configs.py
```

## 期望输出

```
$ python -m catamount doctor --config config.yaml
catamount doctor — 10/10 项通过
✅ abi ioctl numbers   APPEND=0x50004d70 RUN=0x00004d71 NEXT=0x90004d72
✅ mount end-to-end    根 4 条 / 节点 10 / 首个文件 32B

$ python -m catamount eval --suite smoke
通过 5/5  用时 14.7 ms

$ python scripts/check_configs.py
13/13 通过
```

## GitHub Actions

```yaml
- uses: actions/setup-python@v5
  with:
    python-version: "3.13"
- run: python -m compileall -q catamount
- run: python -m catamount doctor --config config.yaml
- run: python -m catamount eval --suite smoke
- run: python scripts/check_configs.py
```

## 为什么是这四个

| 步骤 | 抓什么 | 耗时 |
|---|---|---|
| `compileall` | 语法错、缩进错、意外的编码问题 | <1s |
| `doctor` | 10 项端到端（帧、ioctl、VFS、配置、预算） | ~0.3s |
| `eval smoke` | 5 个核心语义（根形状、硬链接、只读、帧） | ~15ms |
| `check_configs` | **所有预设可加载** | <1s |

`check_configs` 这一步看着平淡，但它防的是最阴的一类腐烂：
**配置文件存在、格式正确、文档里写着，但没有一行代码路径能到达它**。

## 完整 CI

`.github/workflows/ci.yml` 里是 5 个 job：
`syntax`（5 个 Python 版本）/ `doctor` / `eval`（4 套件矩阵）/
`bench` / `docker`。

## 边界

- `doctor` 需要能写 `/tmp`。极简容器里要确保有。
- `eval smoke` 走 `memory` transport，不需要网络。这是刻意的：
  CI 里跑真实 MCP 服务器会因为网络抖动变成 flaky。
