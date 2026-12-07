# -*- coding: utf-8 -*-

"""`catamount tool-run`：脚本 exec 之后真正被调用的那个入口。

脚本里写的是 `exec "$CATAMOUNT_HELPER" tool-run <server>/<tool> --pretty=... -- <args>`，
所以这个模块必须能在**没有挂载点**的情况下独立工作——它只需要一个 config。

这就是"可执行脚本 + helper"相对"把逻辑塞进挂载层"的好处：
工具能在挂载之外单独被调用、单独被测试、单独被 replay。
"""
from __future__ import annotations

import json
import sys

from ..tools.argv import decode_args, parse_argv
from .executor import Executor
from .jsonout import render


def run_tool(config: dict, qualified: str, argv: list[str], *,
             pretty: bool | None = None, handler_factory=None) -> tuple[int, bytes, bytes]:
    """返回 (exit_code, stdout, stderr)。"""
    if "/" not in qualified:
        return 2, b"", b'{"error":"tool must be <server>/<tool>"}\n'
    server, _, tool = qualified.partition("/")
    raw = parse_argv(argv)
    if pretty is None:
        marker = raw.pop("pretty", None)
        pretty = marker not in (False, "false", "False", 0, None)
    else:
        raw.pop("pretty", None)
    spec = _find_server(config, server)
    if spec is None:
        msg = {"error": f"unknown server {server!r}",
               "hint": "config.yaml 的 servers 里没有这个名字"}
        return 2, b"", (json.dumps(msg, ensure_ascii=False) + "\n").encode("utf-8")
    tools = _tool_schemas(spec)
    schema = tools.get(tool, {})
    try:
        arguments = decode_args(raw, schema)
    except Exception as exc:  # noqa: BLE001 - 参数错误要能读，不要 traceback
        msg = {"error": f"{type(exc).__name__}: {exc}", "tool": qualified}
        return 2, b"", (json.dumps(msg, ensure_ascii=False) + "\n").encode("utf-8")

    ex = Executor([spec], handler_factory=handler_factory)
    try:
        result = ex.call(server, tool, arguments)
    finally:
        ex.close()
    if result.get("isError"):
        text = next((c.get("text", "") for c in result.get("content") or []
                     if c.get("type") == "text"), "tool error")
        msg = {"error": text, "tool": qualified, "arguments": arguments}
        return 2, b"", (json.dumps(msg, ensure_ascii=False) + "\n").encode("utf-8")
    return 0, render(result, pretty=bool(pretty)), b""


def _find_server(config: dict, name: str) -> dict | None:
    for spec in config.get("servers") or []:
        if spec.get("name") == name:
            return spec
    return None


def _tool_schemas(spec: dict) -> dict:
    """从 spec 里取工具 schema。fixture 服务器直接读数据；真实服务器走发现。"""
    if spec.get("transport") == "memory" and spec.get("fixture"):
        from ..data import fixtures

        fx = fixtures.get(spec["fixture"])
        return {t["name"]: t.get("inputSchema") or {} for t in fx.get("tools", [])}
    inline = spec.get("tools")
    if isinstance(inline, list):
        return {t.get("name"): t.get("inputSchema") or {} for t in inline if isinstance(t, dict)}
    return {}


def main(config: dict, argv: list[str]) -> int:
    if not argv:
        sys.stderr.write("usage: catamount tool-run <server>/<tool> [--k v ...] [json]\n")
        return 2
    code, out, err = run_tool(config, argv[0], argv[1:])
    if out:
        sys.stdout.buffer.write(out)
    if err:
        sys.stderr.buffer.write(err)
    return code


__all__ = ["run_tool", "main"]
