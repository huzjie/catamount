# -*- coding: utf-8 -*-

"""三种传输：memory（离线/测试）、stdio（本地子进程）、streamable-http（远端）。

共同契约只有一个方法：

    send(frame: bytes) -> bytes      # 一次请求一次响应，不流式

为什么不用流式？挂载点本身是同步的 POSIX 调用，任何"服务端会分多帧回来"
的复杂度都会变成 VFS 层的状态机，收益远小于风险。SSE 事件在这里只被
拼接读取直到 `data:` 完整帧收齐。
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from urllib import error as urlerror
from urllib import request as urlrequest

from ..data import constants
from ..errors import TransportError

_RETRY_HEADERS = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}


class MemoryTransport:
    """把请求直接打给一个本地 handler 函数。

    `handler(msg: dict) -> dict | list[dict] | None` 返回 None 表示通知、无响应。
    这是 fixture 服务器与单元测试的底座，也是"离线可复现"的全部秘密。
    """

    name = "memory"

    def __init__(self, handler, *, latency_ms: float = 0.0, fail_times: int = 0,
                 fail_code: str = "E_TRANSPORT"):
        self.handler = handler
        self.latency_ms = latency_ms
        self.fail_times = fail_times
        self.fail_code = fail_code
        self.calls: list[dict] = []

    def send(self, frame: bytes) -> bytes:
        if self.fail_times > 0:
            self.fail_times -= 1
            raise TransportError(f"injected transport failure ({self.fail_times} left)")
        if self.latency_ms:
            time.sleep(self.latency_ms / 1000.0)
        msg = json.loads(frame.decode("utf-8"))
        self.calls.append(msg)
        out = self.handler(msg)
        if out is None:
            return b""
        return json.dumps(out, ensure_ascii=False).encode("utf-8")

    def close(self) -> None:
        return None


class StdioTransport:
    """起一个子进程，按行写 JSON、按行读 JSON（MCP stdio 传输的标准形态）。"""

    name = "stdio"

    def __init__(self, argv: list[str], *, env: dict | None = None, cwd: str | None = None,
                 timeout_ms: int = 30_000):
        if not argv:
            raise TransportError("stdio transport needs argv", hint="--command 至少给一个可执行文件")
        exe = argv[0]
        if os.path.sep in exe or "/" in exe:
            if not os.path.exists(exe):
                raise TransportError(f"executable not found: {exe}",
                                     hint="stdio:// 后面的 --command 必须是真实可执行路径")
        elif shutil.which(exe) is None:
            raise TransportError(f"executable not on PATH: {exe}",
                                 hint=f"先安装 {exe}，或改用 https:// endpoint")
        self.argv = argv
        self.timeout_ms = timeout_ms
        merged = dict(os.environ)
        merged.update(env or {})
        try:
            self.proc = subprocess.Popen(
                argv,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                env=merged,
                cwd=cwd,
                bufsize=0,
            )
        except OSError as exc:
            raise TransportError(f"cannot spawn {exe}: {exc}") from exc

    def send(self, frame: bytes) -> bytes:
        if self.proc.poll() is not None:
            raise TransportError("stdio server exited", hint="子进程已死；看 server.stderr 或重挂载")
        try:
            self.proc.stdin.write(frame.replace(b"\n", b" ") + b"\n")
            self.proc.stdin.flush()
        except (BrokenPipeError, OSError) as exc:
            raise TransportError(f"write to stdio server failed: {exc}") from exc
        deadline = time.monotonic() + self.timeout_ms / 1000.0
        while time.monotonic() < deadline:
            line = self.proc.stdout.readline()
            if not line:
                raise TransportError("stdio server closed stdout")
            line = line.strip()
            if line:
                return line
        raise TransportError("stdio read timed out", hint=f"超过 {self.timeout_ms}ms 无响应")

    def close(self) -> None:
        try:
            if self.proc.stdin:
                self.proc.stdin.close()
        except OSError:
            pass
        try:
            self.proc.terminate()
            self.proc.wait(timeout=3)
        except (OSError, subprocess.TimeoutExpired):
            try:
                self.proc.kill()
            except OSError:
                pass


class StreamableHttpTransport:
    """HTTP POST + SSE 拼接。

    关键细节：服务器可能回 `text/event-stream`，一个事件里 `data:` 可能多行。
    这里把 `data:` 行按出现顺序拼起来，遇到空行结束一个事件；只取第一个事件的
    JSON（挂载语义下不会有第二个）。
    """

    name = "streamable-http"

    def __init__(self, url: str, *, token: str | None = None, timeout_ms: int = 30_000,
                 max_retries: int = 1):
        if url.startswith("http://") and token:
            raise TransportError(
                "refusing to send a bearer token over http://",
                hint="token 走 https://，或把 token 从配置里去掉",
            )
        self.url = url
        self.token = token
        self.timeout_ms = timeout_ms
        self.max_retries = max_retries
        self.requests = 0

    def _headers(self) -> dict:
        h = dict(_RETRY_HEADERS)
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        return h

    def _post(self, frame: bytes) -> tuple[int, str, bytes]:
        req = urlrequest.Request(self.url, data=frame, headers=self._headers(), method="POST")
        try:
            with urlrequest.urlopen(req, timeout=self.timeout_ms / 1000.0) as resp:
                return resp.status, resp.headers.get("Content-Type", ""), resp.read(constants.MAX_HTTP_BODY)
        except urlerror.HTTPError as exc:
            body = b""
            try:
                body = exc.read(constants.MAX_HTTP_BODY)
            except Exception:  # noqa: BLE001 - 读错误体失败不该掩盖 HTTP 状态
                body = b""
            return exc.code, exc.headers.get("Content-Type", "") if exc.headers else "", body
        except (urlerror.URLError, OSError, TimeoutError) as exc:
            raise TransportError(f"http error: {exc}", hint="检查 endpoint 与网络出口") from exc

    def send(self, frame: bytes) -> bytes:
        last = None
        for attempt in range(self.max_retries + 1):
            self.requests += 1
            try:
                status, ctype, body = self._post(frame)
            except TransportError as exc:
                last = exc
                continue
            if status >= 500 and attempt < self.max_retries:
                last = TransportError(f"server {status}")
                continue
            if status >= 400:
                raise TransportError(
                    f"http {status}: {body[:300].decode('utf-8', 'replace')}",
                    hint="4xx 是请求问题，别重试；先看 body",
                )
            if "event-stream" in ctype:
                return _first_sse_json(body)
            if not body:
                return b""
            return body.strip()
        raise last or TransportError("http retries exhausted")

    def close(self) -> None:
        return None


def _first_sse_json(body: bytes) -> bytes:
    lines = body.decode("utf-8", "replace").splitlines()
    chunk: list[str] = []
    for line in lines:
        if line == "":
            if chunk:
                return "\n".join(chunk).encode("utf-8")
            continue
        if line.startswith("data:"):
            chunk.append(line[5:].lstrip())
    if chunk:
        return "\n".join(chunk).encode("utf-8")
    return b""


def make_transport(spec: dict, *, handler_factory=None):
    """按 mount 配置里的一条 server 定义建 transport。

    spec 形状（与 configs/*.yaml 的 servers 项一致）：
      {name: docs, transport: http, endpoint: https://.../mcp, token_env: MCPFS_BEARER_TOKEN}
      {name: local, transport: stdio, command: ["python", "-m", "catamount.testkit", "serve"]}
      {name: mem,   transport: memory, fixture: docs}
    """
    kind = (spec.get("transport") or "http").lower()
    if kind == "memory":
        if handler_factory is None:
            raise TransportError("memory transport needs handler_factory")
        return MemoryTransport(handler_factory(spec))
    if kind == "stdio":
        cmd = spec.get("command") or []
        if isinstance(cmd, str):
            cmd = cmd.split()
        return StdioTransport(cmd, cwd=spec.get("cwd"), timeout_ms=int(spec.get("timeout_ms", 30_000)))
    if kind in ("http", "https", "streamable-http", "streamable_http"):
        endpoint = spec.get("endpoint") or ""
        if not endpoint:
            raise TransportError("http transport needs endpoint")
        token = None
        if spec.get("token_env"):
            token = os.environ.get(spec["token_env"])
        elif spec.get("token"):
            token = spec["token"]
        return StreamableHttpTransport(
            endpoint, token=token, timeout_ms=int(spec.get("timeout_ms", 30_000)),
            max_retries=int(spec.get("max_retries", 1)),
        )
    raise TransportError(f"unknown transport: {kind}", hint="可用：memory / stdio / http")


__all__ = [
    "MemoryTransport",
    "StdioTransport",
    "StreamableHttpTransport",
    "make_transport",
]
