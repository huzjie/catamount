# -*- coding: utf-8 -*-
"""配置包：把 YAML 变成有默认值、有校验的 dict。"""
from .loader import (
    KNOWN_KEYS,
    KNOWN_SECTIONS,
    apply_defaults,
    dump,
    load,
    load_text,
    parse_mini_yaml,
    validate,
)
from .schema import DEFAULT_SPEC, DEFAULTS, SCHEMA, section_docs

__all__ = [
    "load",
    "load_text",
    "parse_mini_yaml",
    "apply_defaults",
    "validate",
    "dump",
    "KNOWN_SECTIONS",
    "KNOWN_KEYS",
    "SCHEMA",
    "DEFAULTS",
    "DEFAULT_SPEC",
    "section_docs",
]
