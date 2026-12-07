# 评测

## 10 个任务

| 任务 | 验什么 | 套件 |
|---|---|---|
| `root_shape` | 根目录恰好是 `tools` / `resources` / `skills` | smoke, core, runtime |
| `no_empty_dirs` | 只有资源的服务器不出 `tools/` | core |
| `parent_value` | `~value` 父子冲突：文件和目录都能访问 | smoke, core, naming |
| `skill_hardlink` | 两个路径同 inode | smoke, core, naming |
| `collision` | 跨服务器同名两侧都加前缀 | core, naming |
| `nasty_names` | 8 条恶心名字不逃逸 | core, naming |
| `readonly` | 4 种写操作全拒 | smoke, core, runtime |
| `exec_output` | status 1/2/3 三分 | core, runtime |
| `wide_catalog` | 200 资源 → 200 文件 203 目录 | core |
| `abi_frame` | 9 档长度全过，最大净荷 4092 | smoke, core |

## 4 个套件

```bash
python -m catamount eval --suite smoke    # 5 个，最快的健康检查
python -m catamount eval --suite core     # 10 个，全量
python -m catamount eval --suite naming   # 4 个，专测命名
python -m catamount eval --suite runtime  # 3 个，专测执行
```

预期：

```
smoke   5/5
core    10/10
naming  4/4
runtime 3/3
```

## 三种报告

```bash
python -m catamount eval --suite core --format json
python -m catamount eval --suite core --format markdown
python -m catamount eval --suite core --format tsv
```

`--out FILE` 落盘。

## 一个假绿的教训

`collision` 这个任务曾经是假绿的。原来的写法：

```python
m = _mount([{"name": "docs", ...}, {"name": "local", ...}])
names = [...]
ok = ("docs:search" in names and "local:search" in names
      and "search_docs" in names and "fetch_page" in names)
```

问题：**docs fixture 里的工具叫 `search_docs`，压根没有 `search`**。
所以 `"docs:search" in names` 从第一天起就是 False。但因为 `ok` 里
还并列了 `search_docs` 和 `fetch_page`，输出看起来像"部分通过"，
就一直没被当成 bug。

修法：不再依赖"fixture 碰巧撞名"，而是用 `deepcopy` 真的造出两份
同名工具：

```python
a = deepcopy(DEMO_SERVER); a["tools"].append({"name": "search", ...})
b = deepcopy(COLLIDING_SERVER)   # 也有 search
ok = ("alpha:search" in names and "beta:search" in names
      and "search" not in names          # 不允许裸名幸存
      and "fetch_page" in names)         # 唯一名保持原样
```

**"不允许裸名幸存"** 这一条是新加的：如果出现裸 `search`，说明后挂的
服务器静默覆盖了先挂的，而这正是最容易漏掉的情况。

判据：测试如果"从第一天起就不可能通过"，那它就是一个装饰品。写断言
时先手算一遍期望值，跑出来对不上时先怀疑断言。

## 为什么不用 pytest

不需要。`eval/run.py` 自己就是一个 runner，返回结构化的 dict，报告
三种格式。少一个依赖就少一个"在别人机器上装不上"的理由。
