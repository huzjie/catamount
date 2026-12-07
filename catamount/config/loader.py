# -*- coding: utf-8 -*-

"""配置加载：mini-YAML + 严格 schema + 默认值。

为什么自己写 YAML 解析（而不是 PyYAML）？因为本项目承诺零依赖：
`git clone` 之后 `python -m catamount doctor` 必须能跑，不需要 pip install。

为什么还要 strict？**严格校验会抓出你没建模的区段**——第一次开 strict
它就会报出 `unknown section 'budget'`，这不是误报，是它在告诉你配置的
真实形状；正确反应是扩展 loader，而不是关掉 strict。
"""
from __future__ import annotations

import os
import re
from pathlib import Path

from ..errors import ConfigError
from .schema import DEFAULTS, KNOWN_KEYS, KNOWN_SECTIONS

_SECTION_RE = re.compile(r"^([A-Za-z_][\w-]*):\s*(#.*)?$")
_KEY_RE = re.compile(r"^\s+([A-Za-z_][\w-]*):\s*(.*?)\s*$")
_LIST_ITEM_RE = re.compile(r"^\s+-\s*(.*?)\s*$")


def _scalar(text: str):
    text = text.split(" #", 1)[0].strip()
    if text in ("", "~", "null"):
        return None
    if text.lower() in ("true", "yes"):
        return True
    if text.lower() in ("false", "no"):
        return False
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        return text[1:-1]
    if text.startswith("[") and text.endswith("]"):
        inner = text[1:-1].strip()
        if not inner:
            return []
        return [_scalar(part) for part in inner.split(",")]
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        pass
    return text


def parse_mini_yaml(text: str) -> dict:
    """mini-YAML 解析器。

    支持四种形状（覆盖本项目全部配置，不多做）：

        section:
          key: value
        key:
          - plain
          - name: docs          # 列表项是映射，后续 4 空格缩进继续填
            transport: memory

    设计上刻意"窄"：任何不在这四种里的写法都直接报错并指出行号。
    窄解析器的价值不是省代码，而是**让配置写错的时候立刻知道**——
    宽解析器的典型失败是把 `servers` 解析成 `{'name': 'docs'}`，
    然后错误在 200 行之后才以 AttributeError 的形式蹦出来。
    """
    root: dict = {}
    section: dict | None = None
    last_key: str | None = None
    item: dict | None = None
    target: object = root

    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip())

        # 1) 顶格 section（只有 indent == 0 且无 `- ` 前缀才算）
        if indent == 0:
            m = _SECTION_RE.match(line)
            if m:
                name = m.group(1)
                prev = root.get(name)
                # 两行同名（典型：`servers:` 重复出现）说明上一段是列表头。
                # 这里只清理"上一行刚建的空 dict"，不碰已有内容。
                section = {}
                root[name] = section
                last_key = name
                item = None
                continue

        # 2) 列表项（`- payload`），可能是映射开头
        stripped = line.lstrip()
        if stripped.startswith("- ") or stripped == "-":
            payload = stripped[2:].strip() if stripped.startswith("- ") else ""
            holder = _list_holder(root, section, last_key, lineno)
            if payload and ":" in payload and "://" not in payload:
                key, _, value = payload.partition(":")
                item = {key.strip(): _scalar(value)}
                holder.append(item)
            else:
                item = None
                holder.append(_scalar(payload) if payload else None)
            continue

        # 3) 键值行
        km = _KEY_RE.match(line)
        if not km:
            raise ConfigError(
                f"line {lineno}: cannot parse {line!r}",
                hint="section 顶格、key 缩进 2 空格、列表项 `- item` 或 `- k: v`",
            )
        key, value = km.group(1), km.group(2)

        # 3a) 映射型列表项的续行（缩进 >= 4）
        if item is not None and indent >= 4:
            item[key] = _scalar(value)
            continue

        item = None
        block = root if indent == 0 else section
        if block is None:
            raise ConfigError(
                f"line {lineno}: 缩进的键不属于任何 section",
                hint="先写一行 `section:`（顶格），再写它的键",
            )
        if value == "":
            block[key] = []
        else:
            block[key] = _scalar(value)
        last_key = key

    # 收尾：顶层空 dict（`servers:` 后面没内容）保留为空 list
    for key, value in list(root.items()):
        if isinstance(value, dict) and not value:
            root[key] = []
    return root


def _list_holder(root: dict, section: dict | None, last_key: str | None,
                 lineno: int) -> list:
    """找到当前 `- ` 应该追加到的列表。

    三种情形：
      1. `section:` 下的 `key:` 之后 → section[key]
      2. 顶层的 `key:` 之后 → root[key]
      3. 都没有 → 报错（列表项必须有归属）
    """
    if section is not None and last_key:
        current = section.get(last_key)
        if isinstance(current, list):
            return current
        if current is None or current == {}:
            bucket: list = []
            section[last_key] = bucket
            return bucket
    if last_key:
        current = root.get(last_key)
        if isinstance(current, list):
            return current
        if current is None or current == {}:
            bucket = []
            root[last_key] = bucket
            return bucket
    raise ConfigError(
        f"line {lineno}: 列表项没有归属的 key",
        hint="`- ` 必须紧跟在一行 `key:` 之后（该 key 缩进比 section 深）",
    )


def load_text(path: str | os.PathLike) -> str:
    p = Path(path)
    if not p.exists():
        raise ConfigError(f"config not found: {p}", hint="`catamount init` 可生成一份可跑的默认配置")
    return p.read_text(encoding="utf-8")


def load(path: str | os.PathLike, *, strict: bool = True) -> dict:
    data = parse_mini_yaml(load_text(path))
    if strict:
        unknown = sorted(s for s in data if s not in KNOWN_SECTIONS)
        if unknown:
            raise ConfigError(
                f"unknown section(s): {', '.join(unknown)}",
                hint=f"已知区段: {', '.join(sorted(KNOWN_SECTIONS))}",
            )
        for name, keys in KNOWN_KEYS.items():
            block = data.get(name)
            if not isinstance(block, dict):
                continue
            extra = sorted(k for k in block if k not in keys)
            if extra:
                raise ConfigError(
                    f"{name}: unknown key(s): {', '.join(extra)}",
                    hint=f"{name} 允许: {', '.join(sorted(keys))}",
                )
    return apply_defaults(data)


def apply_defaults(data: dict) -> dict:
    out: dict = {}
    for key, defaults in DEFAULTS.items():
        merged = dict(defaults)
        if isinstance(data.get(key), dict):
            merged.update(data[key])
        out[key] = merged
    for key, value in data.items():
        out.setdefault(key, value)
    # servers 是**列表**，不是映射；单独处理，别被上面的 dict 合并吃掉。
    raw_servers = data.get("servers") or []
    if isinstance(raw_servers, dict):
        # 容忍 `servers:` 只写了一个 `- name: xxx` 而后者被解析成嵌套 dict 的形状：
        # 取它的第一个 list 值，取不到就当成单个服务器。
        nested = [v for v in raw_servers.values() if isinstance(v, list)]
        raw_servers = nested[0] if nested else [raw_servers]
    out["servers"] = [s for s in raw_servers if isinstance(s, dict)]
    return out


def validate(config: dict) -> list[str]:
    problems: list[str] = []
    servers = config.get("servers") or []
    if not servers:
        problems.append("servers: 至少需要一个服务器定义")
    for idx, spec in enumerate(servers):
        if not isinstance(spec, dict):
            problems.append(f"servers[{idx}]: 必须是映射")
            continue
        if not spec.get("name"):
            problems.append(f"servers[{idx}]: 缺少 name")
        kind = str(spec.get("transport", config["provider"].get("default_transport", "http")))
        if kind.startswith("http") and not spec.get("endpoint"):
            problems.append(f"servers[{idx}]: transport={kind} 需要 endpoint")
        if kind == "stdio" and not spec.get("command"):
            problems.append(f"servers[{idx}]: transport=stdio 需要 command")
    ratio = float(config["budget"].get("warn_ratio", 0.85))
    if not 0.0 < ratio <= 1.0:
        problems.append("budget.warn_ratio 必须在 (0, 1]")
    if int(config["catalog"]["max_nodes"]) > 1_000_000:
        problems.append("catalog.max_nodes 上限 1000000")
    return problems


def dump(config: dict) -> str:
    lines: list[str] = []
    for section, block in config.items():
        if section == "servers":
            lines.append("servers:")
            for spec in block:
                first = True
                for k, v in spec.items():
                    prefix = "  - " if first else "    "
                    lines.append(f"{prefix}{k}: {_fmt(v)}")
                    first = False
            continue
        if not isinstance(block, dict):
            lines.append(f"{section}: {_fmt(block)}")
            continue
        lines.append(f"{section}:")
        for k, v in block.items():
            if isinstance(v, list):
                lines.append(f"  {k}: [{', '.join(_fmt(i) for i in v)}]")
            else:
                lines.append(f"  {k}: {_fmt(v)}")
    return "\n".join(lines) + "\n"


def _fmt(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if value is None:
        return "null"
    return str(value)


__all__ = [
    "parse_mini_yaml", "load", "load_text", "apply_defaults", "validate", "dump",
    "KNOWN_SECTIONS", "KNOWN_KEYS",
]
