# -*- coding: utf-8 -*-

"""把 data/fixtures.py 里的纯数据翻译成可运行的 JSON-RPC handler。"""
from __future__ import annotations

import hashlib
import json
import re
import sys

from ..data import fixtures
from ..mcp.jsonrpc import (
    INTERNAL_ERROR,
    INVALID_PARAMS,
    METHOD_NOT_FOUND,
    PARSE_ERROR,
)


class FixtureServer:
    """一个确定性的 MCP 服务器。

    `fail_next` 用来在测试里注入一次 RPC 错误，验证上层不会把
    服务器错误当成空结果处理。
    """

    def __init__(self, spec: dict):
        self.spec = spec
        self.name = spec.get("name", "fixture")
        self.tools = {t["name"]: t for t in spec.get("tools", [])}
        self.behavior = spec.get("toolBehavior", {})
        self.resources = {r["uri"]: r for r in spec.get("resources", [])}
        self.templates = spec.get("resourceTemplates", [])
        self.skills = {s["name"]: s for s in spec.get("skills", [])}
        self.calls: list[tuple[str, dict]] = []
        self.fail_next = 0
        self.supports_subscribe = bool((spec.get("capabilities") or {}).get("resources", {})
                                       .get("subscribe"))

    # -- 分发 ------------------------------------------------------------
    def handle(self, msg: dict):
        if "id" not in msg:
            self.calls.append((msg.get("method", ""), msg.get("params") or {}))
            return None
        rid = msg["id"]
        method = msg.get("method", "")
        params = msg.get("params") or {}
        if self.fail_next > 0:
            self.fail_next -= 1
            return _err(rid, INTERNAL_ERROR, "injected fixture failure")
        try:
            result = self._dispatch(method, params)
        except _Rpc as exc:
            return _err(rid, exc.code, exc.message)
        except Exception as exc:  # noqa: BLE001 - 服务器侧兜底，返回可读内部错误
            return _err(rid, INTERNAL_ERROR, f"{type(exc).__name__}: {exc}")
        self.calls.append((method, params))
        return {"jsonrpc": "2.0", "id": rid, "result": result}

    def _dispatch(self, method: str, params: dict):
        if method == "initialize":
            return {
                "protocolVersion": self.spec.get("protocolVersion", "2026-11"),
                "capabilities": self.spec.get("capabilities", {}),
                "serverInfo": self.spec.get("serverInfo", {}),
                "instructions": self.spec.get("instructions", ""),
            }
        if method == "tools/list":
            return {"tools": [self.tools[n] for n in sorted(self.tools)]}
        if method == "tools/call":
            return self._call_tool(params)
        if method == "resources/list":
            items = [{k: v for k, v in r.items() if k not in ("text", "blob")}
                     for r in self.resources.values()]
            return {"resources": sorted(items, key=lambda r: r["uri"])}
        if method == "resources/templates/list":
            return {"resourceTemplates": self.templates}
        if method == "resources/read":
            return self._read_resource(params)
        if method == "resources/subscribe":
            if not self.supports_subscribe:
                raise _Rpc(INVALID_PARAMS, "resources/subscribe not advertised")
            return {}
        if method == "skills/list":
            return {"skills": [
                {"name": s["name"], "description": s.get("description", ""),
                 "files": sorted(s["files"])}
                for s in self.skills.values()
            ]}
        if method == "skills/read":
            skill = self.skills.get(params.get("skill", ""))
            if skill is None:
                raise _Rpc(INVALID_PARAMS, f"unknown skill {params.get('skill')!r}")
            path = params.get("path", "")
            if path not in skill["files"]:
                raise _Rpc(INVALID_PARAMS, f"unknown skill file {path!r}")
            return {"skill": skill["name"], "path": path,
                    "content": skill["files"][path],
                    "digest": hashlib.sha256(skill["files"][path].encode()).hexdigest()}
        raise _Rpc(METHOD_NOT_FOUND, f"method not found: {method}")

    # -- 工具 ------------------------------------------------------------
    def _call_tool(self, params: dict):
        name = params.get("name", "")
        if name not in self.tools:
            raise _Rpc(INVALID_PARAMS, f"unknown tool {name!r}")
        args = params.get("arguments") or {}
        if not isinstance(args, dict):
            raise _Rpc(INVALID_PARAMS, "arguments must be an object")
        spec = self.tools[name]
        _check_args(spec.get("inputSchema") or {}, args)
        beh = self.behavior.get(name, {"kind": "text"})
        for marker in beh.get("failOn", []):
            if marker in json.dumps(args, ensure_ascii=False):
                return {"isError": True,
                        "content": [{"type": "text", "text": f"not found: {marker}"}]}
        kind = beh.get("kind", "text")
        if kind == "json":
            payload = {"tool": name, "arguments": args,
                       "endpoints": ["/v1/chat", "/v1/embed", "/v1/files"]}
            return {"structuredContent": payload,
                    "content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}]}
        if name.startswith("search"):
            q = str(args.get("query") or args.get("pattern") or "")
            limit = int(args.get("limit", 5) or 5)
            hits = [f"hit-{i}: {q} (match)" for i in range(1, min(limit, 3) + 1)]
            body = "\n".join(hits) if q else "no query"
            return {"content": [{"type": "text", "text": body}]}
        return {"content": [{"type": "text", "text": f"{name} ok: {json.dumps(args, ensure_ascii=False)}"}]}

    # -- 资源 ------------------------------------------------------------
    def _read_resource(self, params: dict):
        uri = params.get("uri", "")
        if uri in self.resources:
            entry = self.resources[uri]
            return {"contents": [{
                "uri": uri,
                "mimeType": entry.get("mimeType", "text/plain"),
                "text": entry.get("text", ""),
            }]}
        m = re.match(r"^records://team/([A-Za-z0-9_-]+)$", uri)
        if m:
            return {"contents": [{
                "uri": uri,
                "mimeType": "application/json",
                "text": json.dumps({"team": m.group(1), "members": 7}, ensure_ascii=False),
            }]}
        raise _Rpc(INVALID_PARAMS, f"unknown resource {uri!r}")

    # -- 工具函数 --------------------------------------------------------
    def catalog_bytes(self) -> int:
        blob = json.dumps({
            "tools": self.tools, "resources": self.resources,
            "templates": self.templates, "skills": self.skills,
        }, ensure_ascii=False)
        return len(blob.encode("utf-8"))

    def call_log(self) -> list[dict]:
        return [{"method": m, "params": p} for m, p in self.calls]


class _Rpc(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def _err(rid, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": message}}


def _check_args(schema: dict, args: dict) -> None:
    props = schema.get("properties") or {}
    for key in schema.get("required", []) or []:
        if key not in args:
            raise _Rpc(INVALID_PARAMS, f"missing required argument {key!r}")
    if schema.get("additionalProperties") is False:
        extra = [k for k in args if k not in props]
        if extra:
            raise _Rpc(INVALID_PARAMS, f"unexpected arguments: {', '.join(sorted(extra))}")
    for key, value in args.items():
        spec = props.get(key)
        if not spec:
            continue
        want = spec.get("type")
        actual = _json_type(value)
        if want and actual != want and not (want == "number" and actual == "integer"):
            raise _Rpc(INVALID_PARAMS, f"{key}: expected {want}, got {actual}")
        enum = spec.get("enum")
        if enum and value not in enum:
            raise _Rpc(INVALID_PARAMS, f"{key}: {value!r} not in {enum}")


def _json_type(value) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    return "object"


def build_from_fixture(name: str) -> FixtureServer:
    return FixtureServer(fixtures.get(name))


def main(argv: list[str] | None = None) -> int:
    """stdio 入口：`python -m catamount.testkit serve --fixture docs`"""
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] != "serve":
        print("usage: python -m catamount.testkit serve --fixture <name>", file=sys.stderr)
        return 2
    fixture = "docs"
    if "--fixture" in argv:
        fixture = argv[argv.index("--fixture") + 1]
    server = build_from_fixture(fixture)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            out = _err(None, PARSE_ERROR, "invalid JSON")
        else:
            out = server.handle(msg)
        if out is not None:
            sys.stdout.write(json.dumps(out, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


__all__ = ["FixtureServer", "build_from_fixture", "main"]
