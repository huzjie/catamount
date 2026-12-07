# config — 配置

## 职责

mini-YAML 解析 + schema 校验 + `dump` 反向输出。零依赖，只支持
本项目用到的子集。

## 关键符号

| 符号 | 作用 |
|---|---|
| `load(path) -> dict` | 解析并套默认值 |
| `validate(cfg) -> list[str]` | 返回问题列表（空 = OK） |
| `dump(cfg) -> str` | 反向输出 YAML |
| `DEFAULT_SPEC` | 默认值全表 |
| `SECTIONS` / `FIELDS` | schema 定义 |

## 用法

```python
from catamount.config import load, validate, dump

cfg = load("config.yaml")
problems = validate(cfg)
if problems:
    for p in problems:
        print("问题:", p)

print(dump(cfg))
```

## 不变量

1. **只支持子集**：嵌套 dict、`- ` 列表、`key: value`、注释、行内
   `[1,2]`。不支持锚点、多行字符串、复杂嵌套。
2. **顶层 `servers:` 列表**支持 `servers:` 后跟 `- name: x` 的形状。
   这个形状曾反复解析错（`last_key` 归属 + 空 dict 换 list）。
3. **加载时套默认值**。所以 `load()` 返回的 dict 一定字段齐全。
4. **`validate` 返回列表**，不是抛异常——调用方决定怎么报。

## 什么时候别用它

- 不要用它解析别人的 YAML（只保证本项目配置能解析）。
- 不要依赖 `dump` 的格式稳定性（它是给人看的，不是机器格式）。
- 需要完整 YAML 就装 `pyyaml` 换 loader，但默认路径保持零依赖。
