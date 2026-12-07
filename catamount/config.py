# -*- coding: utf-8 -*-

"""mount 配置：mini-YAML 解析 + 严格 schema 校验。

为什么自己写 YAML 解析？因为要零依赖。为什么还要 strict？
**严格校验会抓出你没建模的区段**——第一次开 strict 时它就会告诉你
配置里真有 `budget` / `faults` 这些东西。这不是误报，是它在告诉你
配置的真实形状；正确反应是扩展 loader，而不是关掉 strict。
"""
from __future__ import annotations

import os
import re
from pathlib import Path

from .errors import ConfigError

KNOWN_SECTIONS = {
    "mount", "catalog", "cache", "skills", "servers", "budget", "faults",
    "naming", "tools", "obs", "provider", "expected", "eval", "replay",
}

KNOWN_KEYS = {
    "mount": {"root", "named", "readonly", "default_timeout_ms"},
    "catalog": {"max_nodes", "max_bytes", "follow_templates", "include_prompts"},
    "cache": {"max_entries", "max_bytes", "default_ttl_ms", "warm_on_mount"},
    "skills": {"verify_digest", "max_file_bytes", "allow_dynamic"},
    "budget": {"warn_ratio", "fail_on_overflow"},
    "faults": {"latency_ms", "fail_times", "drop_after", "budget_multiplier"},
    "naming": {"digest_prefix", "collision_prefix", "reserved_server_prefix"},
    "tools": {"default_timeout_s", "allow_background", "max_args_bytes"},
    "obs": {"http", "trace_ring"},
    "provider": {"default_transport", "retry"},
    "eval": {"suite", "seeds", "task_set"},
    "replay": {"dir", "strict_digest"},
}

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
    if (text.startswith('"') and text.endswith('"')) or (text.startswith("'") and text.endswith("'")):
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
    """只支持本项目用到的形状：两层 section/key、列表项、行内列表、注释。"""
    root: dict = {}
    section: dict | None = None
    pending_list_key: str | None = None
    for raw in text.splitlines():
        line = raw.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = _SECTION_RE.match(line)
        if m:
            name = m.group(1)
            section = {}
            root[name] = section
            pending_list_key = None
            continue
        if section is None:
            if ":" in line:
                key, _, value = line.partition(":")
                root[key.strip()] = _scalar(value)
            continue
        li = _LIST_ITEM_RE.match(line)
        if li and pending_list_key:
            section.setdefault(pending_list_key, [])
            if isinstance(section[pending_list_key], list):
                section[pending_list_key].append(_scalar(li.group(1)))
            continue
        km = _KEY_RE.match(line)
        if km:
            key, value = km.group(1), km.group(2)
            if value == "":
                section[key] = []
                pending_list_key = key
            else:
                section[key] = _scalar(value)
                pending_list_key = None
            continue
        raise ConfigError(f"cannot parse line: {line!r}",
                          hint="检查缩进：section 用 0 空格，key 用 2 空格，列表项用 `- `")
    return root


def load_text(path: str | os.PathLike) -> str:
    p = Path(path)
    if not p.exists():
        raise ConfigError(f"config not found: {p}", hint="先跑 `catamount init` 生成默认配置")
    return p.read_text(encoding="utf-8")


def load(path: str | os.PathLike, *, strict: bool = True) -> dict:
    """读配置 + 补默认值 + 校验。"""
    data = parse_mini_yaml(load_text(path))
    if strict:
        unknown = [s for s in data if s not in KNOWN_SECTIONS]
        if unknown:
            raise ConfigError(
                f"unknown section(s): {', '.join(sorted(unknown))}",
                hint=f"已知区段: {', '.join(sorted(KNOWN_SECTIONS))}",
            )
        for name, keys in KNOWN_KEYS.items():
            block = data.get(name)
            if not isinstance(block, dict):
                continue
            extra = [k for k in block if k not in keys]
            if extra:
                raise ConfigError(
                    f"{name}: unknown key(s): {', '.join(sorted(extra))}",
                    hint=f"{name} 允许的键: {', '.join(sorted(keys))}",
                )
    return apply_defaults(data)


DEFAULTS = {
    "mount": {"root": "./mnt", "named": False, "readonly": True, "default_timeout_ms": 30000},
    "catalog": {"max_nodes": 262144, "max_bytes": 67108864, "follow_templates": True,
                "include_prompts": False},
    "cache": {"max_entries": 256, "max_bytes": 16777216, "default_ttl_ms": 30000,
              "warm_on_mount": False},
    "skills": {"verify_digest": True, "max_file_bytes": 1048576, "allow_dynamic": True},
    "budget": {"warn_ratio": 0.85, "fail_on_overflow": True},
    "faults": {"latency_ms": 0, "fail_times": 0, "drop_after": 0, "budget_multiplier": 1.0},
    "naming": {"digest_prefix": 8, "collision_prefix": True, "reserved_server_prefix": "~server-"},
    "tools": {"default_timeout_s": 120, "allow_background": True, "max_args_bytes": 8388608},
    "obs": {"http": 0, "trace_ring": 512},
    "provider": {"default_transport": "http", "retry": 1},
    "eval": {"suite": "smoke", "seeds": [1, 2, 3], "task_set": "core"},
    "replay": {"dir": "./data/replay", "strict_digest": True},
}


def apply_defaults(data: dict) -> dict:
    out = {}
    for key, defaults in DEFAULTS.items():
        merged = dict(defaults)
        merged.update(data.get(key) or {})
        out[key] = merged
    for key, value in data.items():
        if key not in out:
            out[key] = value
    out.setdefault("servers", data.get("servers") or [])
    return out


def validate(config: dict) -> list[str]:
    """语义层面的校验（越界、互斥）。返回错误列表而不是抛异常。"""
    problems: list[str] = []
    if not config.get("servers"):
        problems.append("servers: 至少需要一个服务器定义")
    for idx, spec in enumerate(config.get("servers") or []):
        if not isinstance(spec, dict):
            problems.append(f"servers[{idx}]: 必须是映射")
            continue
        if not spec.get("name"):
            problems.append(f"servers[{idx}]: 缺少 name")
        kind = spec.get("transport", config["provider"]["default_transport"])
        if kind in ("http", "https", "streamable-http") and not spec.get("endpoint"):
            problems.append(f"servers[{idx}]: transport=http 需要 endpoint")
        if kind == "stdio" and not spec.get("command"):
            problems.append(f"servers[{idx}]: transport=stdio 需要 command")
    ratio = float(config["budget"].get("warn_ratio", 0.85))
    if not 0.0 < ratio <= 1.0:
        problems.append("budget.warn_ratio 必须在 (0, 1] 内")
    if int(config["catalog"]["max_nodes"]) > 1_000_000:
        problems.append("catalog.max_nodes 上限 1e6（再大挂载会不可用）")
    return problems


def dump(config: dict) -> str:
    """回写成 mini-YAML（作为 `catamount config print` 的输出）。"""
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
    "KNOWN_SECTIONS", "KNOWN_KEYS", "DEFAULTS",
    "parse_mini_yaml", "load", "load_text", "apply_defaults", "validate", "dump",
]
