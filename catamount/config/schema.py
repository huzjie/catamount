# -*- coding: utf-8 -*-

"""配置 schema 的单一事实来源。

KNOWN_KEYS 里每个键都必须在 DEFAULTS 里有默认值，
`doctor` 会断言这一点（`test_schema_defaults_cover_keys`）。
"""
from __future__ import annotations

KNOWN_SECTIONS = frozenset({
    "mount", "catalog", "cache", "skills", "servers", "budget", "faults",
    "naming", "tools", "obs", "provider", "expected", "eval", "replay",
})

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

DEFAULTS = {
    "mount": {"root": "./mnt", "named": False, "readonly": True, "default_timeout_ms": 30000},
    "catalog": {"max_nodes": 262144, "max_bytes": 67108864, "follow_templates": True,
                "include_prompts": False},
    "cache": {"max_entries": 256, "max_bytes": 16777216, "default_ttl_ms": 30000,
              "warm_on_mount": False},
    "skills": {"verify_digest": True, "max_file_bytes": 1048576, "allow_dynamic": True},
    "budget": {"warn_ratio": 0.85, "fail_on_overflow": True},
    "faults": {"latency_ms": 0, "fail_times": 0, "drop_after": 0, "budget_multiplier": 1.0},
    "naming": {"digest_prefix": 8, "collision_prefix": True,
               "reserved_server_prefix": "~server-"},
    "tools": {"default_timeout_s": 120, "allow_background": True, "max_args_bytes": 8388608},
    "obs": {"http": 0, "trace_ring": 512},
    "provider": {"default_transport": "http", "retry": 1},
    "eval": {"suite": "smoke", "seeds": [1, 2, 3], "task_set": "core"},
    "replay": {"dir": "./data/replay", "strict_digest": True},
}

SCHEMA = {
    "mount": {"root": "str", "named": "bool", "readonly": "bool", "default_timeout_ms": "int"},
    "catalog": {"max_nodes": "int", "max_bytes": "int", "follow_templates": "bool",
                "include_prompts": "bool"},
    "cache": {"max_entries": "int", "max_bytes": "int", "default_ttl_ms": "int",
              "warm_on_mount": "bool"},
    "skills": {"verify_digest": "bool", "max_file_bytes": "int", "allow_dynamic": "bool"},
    "budget": {"warn_ratio": "float", "fail_on_overflow": "bool"},
    "faults": {"latency_ms": "int", "fail_times": "int", "drop_after": "int",
               "budget_multiplier": "float"},
    "naming": {"digest_prefix": "int", "collision_prefix": "bool",
               "reserved_server_prefix": "str"},
    "tools": {"default_timeout_s": "int", "allow_background": "bool", "max_args_bytes": "int"},
    "obs": {"http": "int", "trace_ring": "int"},
    "provider": {"default_transport": "str", "retry": "int"},
    "eval": {"suite": "str", "seeds": "list", "task_set": "str"},
    "replay": {"dir": "str", "strict_digest": "bool"},
}

DEFAULT_SPEC = {
    "mount": dict(DEFAULTS["mount"]),
    "catalog": dict(DEFAULTS["catalog"]),
    "cache": dict(DEFAULTS["cache"]),
    "skills": dict(DEFAULTS["skills"]),
    "budget": dict(DEFAULTS["budget"]),
    "naming": dict(DEFAULTS["naming"]),
    "tools": dict(DEFAULTS["tools"]),
    "obs": dict(DEFAULTS["obs"]),
    "provider": dict(DEFAULTS["provider"]),
    "eval": dict(DEFAULTS["eval"]),
    "replay": dict(DEFAULTS["replay"]),
    "servers": [
        {"name": "docs", "transport": "memory", "fixture": "docs"},
    ],
}


def section_docs() -> dict:
    return {
        "mount": "挂载点位置与只读开关",
        "catalog": "发现阶段的节点数/字节预算",
        "cache": "资源字节缓存容量与默认 TTL",
        "skills": "技能文件校验与大小上限",
        "budget": "预警阈值与溢出时是否失败",
        "faults": "故障注入（仅测试用）",
        "naming": "命名编码的可调参数",
        "tools": "工具调用超时与参数上限",
        "obs": "HTTP 观测端口与 trace 环大小",
        "provider": "默认传输与重试次数",
        "eval": "评测套件、种子、任务集",
        "replay": "回放目录与 digest 严格性",
        "servers": "服务器列表（每个是 mapping）",
    }


__all__ = ["KNOWN_SECTIONS", "KNOWN_KEYS", "DEFAULTS", "SCHEMA", "DEFAULT_SPEC", "section_docs"]
