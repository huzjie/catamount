# -*- coding: utf-8 -*-

"""HTTP 控制面（零依赖，纯 stdlib）。

五个端点，够用了：

    GET  /health      存活 + 版本
    GET  /v1/spec     完整挂载清单（catalog + namespace + 统计）
    GET  /v1/search?q=...   本地检索
    POST /v1/call     执行一次工具调用（JSON body: {server, tool, arguments}）
    GET  /metrics     计数器（Prometheus 文本格式）

为什么不做 RPC 流式？因为挂载层的价值在"getattr/read 是同步的"，
控制面只是辅助观测，加流式只会带来状态机复杂度。
"""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from ..data import constants
from ..version import version_string


class Handler(BaseHTTPRequestHandler):
    server_version = "catamount/1.0"
    mount = None
    started = 0.0
    calls = 0
    lock = threading.Lock()

    def log_message(self, fmt, *args):  # noqa: A003 - 静默访问日志，避免污染 stdout
        return

    # -- 路由 ------------------------------------------------------------
    def do_GET(self):  # noqa: N802 - stdlib 约定
        path = urlparse(self.path).path
        if path == "/health":
            return self._json({"ok": True, "version": version_string(),
                               "uptime_s": round(_uptime(), 3)})
        if path == "/v1/spec":
            return self._json(self.mount.summary() | {"digest": self.mount.digest()})
        if path == "/v1/search":
            qs = parse_qs(urlparse(self.path).query)
            needle = (qs.get("q") or [""])[0]
            if not needle:
                return self._json({"error": "missing q"}, status=400)
            scope = qs.get("scope") or ["tools", "resources", "skills"]
            hits = self.mount.search(needle, scope=tuple(scope))
            return self._json({"needle": needle, "hits": hits, "count": len(hits)})
        if path == "/metrics":
            return self._text(self._metrics())
        return self._json({"error": "not found", "path": path}, status=404)

    def do_POST(self):  # noqa: N802
        path = urlparse(self.path).path
        if path != "/v1/call":
            return self._json({"error": "not found"}, status=404)
        length = int(self.headers.get("Content-Length") or 0)
        if length > constants.MAX_HTTP_BODY:
            return self._json({"error": "body too large"}, status=413)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            body = json.loads(raw)
        except json.JSONDecodeError as exc:
            return self._json({"error": f"invalid JSON: {exc.msg}"}, status=400)
        server = body.get("server", "")
        tool = body.get("tool", "")
        args = body.get("arguments") or {}
        if not server or not tool:
            return self._json({"error": "server and tool are required"}, status=400)
        path_hint = f"tools/{tool}"
        try:
            result = self.mount.exec_tool(path_hint, _args_to_argv(args))
        except Exception as exc:  # noqa: BLE001 - 控制面必须把错误变成 JSON
            return self._json({"error": f"{type(exc).__name__}: {exc}"}, status=400)
        with self.lock:
            type(self).calls += 1
        return self._json({"code": result["code"],
                           "stdout": result["stdout"].decode("utf-8", "replace"),
                           "stderr": result["stderr"].decode("utf-8", "replace")})

    # -- 输出 ------------------------------------------------------------
    def _json(self, obj, status: int = 200) -> None:
        blob = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(blob)))
        self.end_headers()
        self.wfile.write(blob)

    def _text(self, text: str, status: int = 200) -> None:
        blob = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(blob)))
        self.end_headers()
        self.wfile.write(blob)

    def _metrics(self) -> str:
        s = self.mount.summary()
        lines = [
            "# HELP catamount_inodes inode count",
            "# TYPE catamount_inodes gauge",
            f"catamount_inodes {s['inodes']}",
            "# HELP catamount_nodes catalog node count",
            "# TYPE catamount_nodes gauge",
            f"catamount_nodes {s['catalog']['nodes']}",
            "# HELP catamount_tool_calls tool calls served",
            "# TYPE catamount_tool_calls counter",
            f"catamount_tool_calls {self.calls}",
            "# HELP catamount_vfs_ops vfs operation count",
            "# TYPE catamount_vfs_ops counter",
        ]
        for op, count in sorted(s["stats"]["counts"].items()):
            lines.append(f'catamount_vfs_ops{{op="{op}"}} {count}')
        return "\n".join(lines) + "\n"


def _uptime() -> float:
    import time

    return time.monotonic() - Handler.started


def _args_to_argv(args: dict) -> list[str]:
    out = []
    for key in sorted(args):
        value = args[key]
        if isinstance(value, (dict, list)):
            out.append(f"--{key}={json.dumps(value, ensure_ascii=False)}")
        elif isinstance(value, bool):
            out.append(f"--{key}={str(value).lower()}")
        else:
            out.append(f"--{key}={value}")
    return out


def serve(config: dict, *, host: str = "127.0.0.1", port: int = 8770,
          once: bool = False) -> int:
    import time

    from ..util_session import open_mount

    ctx = open_mount(config=config)
    mount = ctx.__enter__()
    Handler.mount = mount
    Handler.started = time.monotonic()
    httpd = ThreadingHTTPServer((host, port), Handler)
    print(f"catamount control plane on http://{host}:{port}")
    print("  GET /health  /v1/spec  /v1/search?q=  /metrics   POST /v1/call")
    try:
        if once:
            httpd.handle_request()
            return 0
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nstopping")
    finally:
        httpd.server_close()
        ctx.__exit__(None, None, None)
    return 0


__all__ = ["serve", "Handler"]
