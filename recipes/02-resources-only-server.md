
# 配方 02：服务器只提供资源，没有工具

## 场景

一台服务器只暴露 `resources/*`（比如一个知识库）。它没有工具、
没有技能、没有 prompts。

## 配置

```yaml
# configs/resources-only.yaml
catalog:
  include_prompts: false
server:
  - name: kb
    transport: memory
    fixture: kb
```

## 命令

```bash
python -m catamount ls --config configs/resources-only.yaml /
python -m catamount eval --suite core
```

## 期望输出

```
$ python -m catamount ls --config configs/resources-only.yaml /
['.', 'resources/']

$ python -m catamount eval --suite core
✅ no_empty_dirs   只有 resources 的服务器不出现 tools/（实际 ['resources/']）
```

## 为什么

**空目录不该出现**。

如果根下出现一个空的 `tools/`，agent 的第一反应是"工具没加载出来，
可能哪里配错了"，然后它会花 5~10 轮排查一个不存在的问题：
重新 `ls`、试 `find`、看 `--help`、甚至去读配置文件。

这是最典型的一类"接口在说谎"。空目录不是"没有工具"，是"我以为
有工具但没找到"。正确做法是**不显示这个目录**。

## 边界

- 如果服务器**应该**有工具但这次没返回（比如握手成功但 `tools/list`
  报错），那也不该显示空目录——应该用 `probe` 去看真实原因。
- `include_prompts: true` 时同理：没有 prompts 就不挂 prompts 目录。
