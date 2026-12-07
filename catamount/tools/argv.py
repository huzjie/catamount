# -*- coding: utf-8 -*-

"""参数编解码：三种输入形态必须等价。

mcpfs README 里明确写了这三条命令发的是同一份输入：

    "$tool" --query 'Responses API streaming' --limit=1
    printf '%s\\n' '{"query":"...","limit":1}' | "$tool"
    "$tool" '{"query":"...","limit":1}'

要做到"等价"，必须先定死类型规则：

- schema 声明 `string` 的字段：原样保留（包括前导零 `007`，不能变 `7`）
- 声明 `integer` / `number` / `boolean` / `null` / `array` / `object`：按 JSON 解析
- **没声明类型的字段**：能解析成 JSON 就当 JSON，否则当字符串
- `--name=--literal` 用于以两个减号开头的值；`--` 之后不再解析选项
"""
from __future__ import annotations

import json

from ..errors import ToolError


def json_scalar(text: str):
    """尽力把文本解析成 JSON 值；失败则返回原文。"""
    if not isinstance(text, str):
        return text
    stripped = text.strip()
    if stripped == "":
        return ""
    if stripped in ("null", "true", "false"):
        return {"null": None, "true": True, "false": False}[stripped]
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        return text


def coerce_typed(value, decl_type: str | None):
    """按 schema 声明的类型转换；类型不符直接报错（别偷偷 stringify）。"""
    if decl_type is None:
        return json_scalar(value) if isinstance(value, str) else value
    if decl_type == "string":
        if isinstance(value, str):
            return value
        if isinstance(value, (int, float, bool)):
            return json.dumps(value, ensure_ascii=False) if not isinstance(value, str) else value
        raise ToolError(f"expected string, got {type(value).__name__}")
    if decl_type == "integer":
        if isinstance(value, bool):
            raise ToolError("expected integer, got boolean")
        if isinstance(value, int):
            return value
        if isinstance(value, str):
            try:
                return int(value.strip())
            except ValueError as exc:
                raise ToolError(f"expected integer, got {value!r}") from exc
        raise ToolError(f"expected integer, got {type(value).__name__}")
    if decl_type == "number":
        if isinstance(value, bool):
            raise ToolError("expected number, got boolean")
        if isinstance(value, (int, float)):
            return float(value)
        if isinstance(value, str):
            try:
                return float(value.strip())
            except ValueError as exc:
                raise ToolError(f"expected number, got {value!r}") from exc
        raise ToolError(f"expected number, got {type(value).__name__}")
    if decl_type == "boolean":
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            low = value.strip().lower()
            if low in ("true", "1", "yes"):
                return True
            if low in ("false", "0", "no"):
                return False
        raise ToolError(f"expected boolean, got {value!r}")
    if decl_type == "array":
        if isinstance(value, list):
            return value
        if isinstance(value, str):
            parsed = json_scalar(value)
            if isinstance(parsed, list):
                return parsed
        raise ToolError(f"expected array, got {value!r}")
    if decl_type == "object":
        if isinstance(value, dict):
            return value
        if isinstance(value, str):
            parsed = json_scalar(value)
            if isinstance(parsed, dict):
                return parsed
        raise ToolError(f"expected object, got {value!r}")
    return value


def schema_types(input_schema: dict) -> dict[str, str | None]:
    props = (input_schema or {}).get("properties") or {}
    out: dict[str, str | None] = {}
    for key, spec in props.items():
        if isinstance(spec, dict):
            out[key] = spec.get("type")
        else:
            out[key] = None
    return out


def parse_argv(argv: list[str]) -> dict:
    """`--name value` / `--name=value` / 裸 JSON 对象 / 裸 JSON 字符串。

    返回**未做类型转换**的原始 dict；类型转换交给 coerce_typed。
    """
    out: dict = {}
    i = 0
    stop = False
    while i < len(argv):
        tok = argv[i]
        if not stop and tok == "--":
            stop = True
            i += 1
            continue
        if not stop and tok.startswith("--") and len(tok) > 2:
            body = tok[2:]
            if "=" in body:
                name, _, value = body.partition("=")
                out[name] = value
                i += 1
                continue
            name = body
            if i + 1 < len(argv):
                nxt = argv[i + 1]
                if not (not stop and nxt.startswith("--") and len(nxt) > 2):
                    out[name] = nxt
                    i += 2
                    continue
            out[name] = True  # 裸 flag
            i += 1
            continue
        # 裸参数
        if tok.startswith("{"):
            parsed = json_scalar(tok)
            if isinstance(parsed, dict):
                out.update(parsed)
                i += 1
                continue
            raise ToolError(f"argument looks like JSON but does not parse: {tok[:60]}")
        if not out:
            parsed = json_scalar(tok)
            if isinstance(parsed, dict):
                out.update(parsed)
                i += 1
                continue
        raise ToolError(
            f"unexpected positional argument: {tok!r}",
            hint="工具只有命名参数：--name value，或直接传一个 JSON 对象",
        )
    return out


def decode_args(raw: dict, input_schema: dict) -> dict:
    """原始 dict → 类型正确的 arguments。未知字段保留（由服务器裁决）。"""
    types = schema_types(input_schema)
    out: dict = {}
    for key, value in raw.items():
        if key in types:
            out[key] = coerce_typed(value, types[key])
        else:
            out[key] = json_scalar(value) if isinstance(value, str) else value
    for key in (input_schema or {}).get("required", []) or []:
        if key not in out:
            raise ToolError(f"missing required argument: {key}", hint="--help 可看完整参数表")
    return out


def encode_args(arguments: dict) -> bytes:
    return json.dumps(arguments, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def args_to_shell(arguments: dict) -> list[str]:
    """反向：把 dict 还原成 `--k=v` 列表（用于 replay 与日志）。"""
    out = []
    for key in sorted(arguments):
        value = arguments[key]
        if isinstance(value, (dict, list)):
            out.append(f"--{key}={json.dumps(value, ensure_ascii=False)}")
        elif isinstance(value, bool):
            out.append(f"--{key}={str(value).lower()}")
        else:
            out.append(f"--{key}={value}")
    return out


__all__ = [
    "json_scalar", "coerce_typed", "schema_types", "parse_argv", "decode_args",
    "encode_args", "args_to_shell",
]
