# -*- coding: utf-8 -*-

"""Mount：POSIX 语义的实现。

支持的操作（与只读文件系统的应有集合一致）：

    getattr / lookup   — 名字解析
    readdir            — 列目录（含 `.`/`..`，`ls -a` 才不会怪异）
    open / read        — 固定快照读取
    exec               — 执行 tools/ 下脚本（本挂载唯一的"写"路径）
    search             — 顶层 search 脚本的语义

明确**不支持**（返回 EROFS / EOPNOTSUPP）：
    write / create / unlink / mkdir / rm rmdir / rename / chmod / truncate

这比"支持但默默失败"诚实得多——很多挂载层在这里静默返回 0，
结果 `cp` 报成功而文件没写进去。
"""
from __future__ import annotations

import hashlib
import json
import os
import time

from ..data import constants, errno_map
from ..namespace.codec import normalize_for_lookup as normalize
from ..tools.argv import decode_args, encode_args, parse_argv
from ..tools.jobs import JobTable
from .handle import HandleTable
from .inode import Inode, InodeTable, Mode
from .oserror_map import OsError, readonly, raise_for
from .stats import StatsCounter


class Mount:
    """一个已挂载的只读命名空间。"""

    def __init__(self, catalog, namespace, *, config: dict | None = None,
                 executor=None, cache=None):
        self.catalog = catalog
        self.ns = namespace
        self.config = config or {}
        self.stats = StatsCounter()
        self.inodes = InodeTable()
        self.handles = HandleTable()
        self.jobs = JobTable()
        self.cache = cache
        self.executor = executor
        self.root = self.ns.named_mount
        self._build_inodes()
        self.mounted_at = time.time()

    # -- 初始化 ----------------------------------------------------------
    def _build_inodes(self) -> None:
        for path, kind, node in self.ns.walk():
            if kind == "dir":
                self.inodes.alloc("dir::" + path, "dir", Mode.DIR, 0)
                continue
            mode = Mode.EXEC if node["kind"] == "tool" else Mode.FILE
            size = 0
            ref = node["ref"]
            if node["kind"] == "tool":
                size = len(getattr(ref, "body", b"") or b"")
            elif node["kind"] == "resource":
                size = getattr(ref, "size", 0)
            elif node["kind"] == "skill_file":
                body = ref.get("body", "")
                size = len(body.encode("utf-8")) if isinstance(body, str) else len(body)
            self.inodes.alloc(node["id"], node["kind"], mode, size)

    # -- 名字解析 --------------------------------------------------------
    def lookup(self, path: str):
        with self.stats.wrap("lookup"):
            p = normalize(path)
            if p == "":
                return {"id": "dir::", "kind": "dir", "ref": {}}
            node = self.ns.lookup(p)
            if node is None:
                raise_for("missing", f"no such entry: {p}", path=p)
            inode = self.inodes.by_node(node["id"])
            if inode is not None:
                inode.atime = time.time()
            return node

    def getattr(self, path: str) -> Inode:
        with self.stats.wrap("getattr"):
            node = self.lookup(path)
            inode = self.inodes.by_node(node["id"])
            if inode is None:
                raise_for("missing", f"no inode for {path}", path=path)
            return inode

    def readdir(self, path: str) -> list[str]:
        with self.stats.wrap("readdir"):
            p = normalize(path)
            if not self.ns.is_dir(p):
                raise_for("not_dir", f"not a directory: {p}", path=p)
            names = self.ns.children(p)
            return ["."] + ([".."] if p else []) + names

    def is_dir(self, path: str) -> bool:
        return self.ns.is_dir(normalize(path))

    def exists(self, path: str) -> bool:
        p = normalize(path)
        return p == "" or self.ns.lookup(p) is not None

    # -- 打开与读取 ------------------------------------------------------
    def open(self, path: str, flags: str = "r") -> int:
        with self.stats.wrap("open"):
            if "w" in flags or "a" in flags or "+" in flags:
                readonly(path, "open for writing")
            node = self.lookup(path)
            if node["kind"] == "dir":
                raise_for("is_dir", f"is a directory: {path}", path=path)
            inode = self.inodes.by_node(node["id"])
            body = self._body_for(node)
            handle = self.handles.open(inode, body, normalize(path))
            handle.opened_at = time.time()
            return handle.fd

    def read(self, fd: int, count: int = -1) -> bytes:
        with self.stats.wrap("read"):
            handle = self.handles.get(fd)
            return handle.read(count)

    def read_all(self, path: str) -> bytes:
        fd = self.open(path)
        try:
            return self.read(fd, -1)
        finally:
            self.handles.close(fd)

    def read_text(self, path: str) -> str:
        return self.read_all(path).decode("utf-8", "replace")

    def close(self, fd: int) -> None:
        self.handles.close(fd)

    def _body_for(self, node: dict) -> bytes:
        kind = node["kind"]
        ref = node["ref"]
        if kind == "tool":
            return getattr(ref, "body", b"") or b""
        if kind == "skill_file":
            body = ref.get("body", "")
            return body.encode("utf-8") if isinstance(body, str) else bytes(body)
        if kind == "resource":
            forbidden = (getattr(ref, "payload", {}) or {}).get("forbidden")
            if forbidden:
                raise OsError(
                    int(forbidden.get("errno", errno_map.EACCES)),
                    "resource is not readable: " + str(getattr(ref, "uri", "")),
                    hint="server advertised the resource but refused bytes",
                    path=getattr(ref, "uri", ""),
                )
            return getattr(ref, "body", b"") or b""
        raise_for("unsupported", f"{kind} is not readable")

    # -- 执行 ------------------------------------------------------------
    def exec_tool(self, path: str, argv: list[str], *, stdin: bytes = b"") -> dict:
        """执行 tools/ 下的脚本。返回 {code, stdout, stderr}。"""
        with self.stats.wrap("exec"):
            node = self.lookup(path)
            if node["kind"] != "tool":
                raise_for("denied", f"not executable: {path}", path=path)
            ref = node["ref"]
            tool = ref.payload["tool"]
            raw = parse_argv(list(argv))
            pretty = True
            if "pretty" in raw:
                marker = raw.pop("pretty")
                pretty = marker not in (False, "false", "False", 0)
            arguments = decode_args(raw, tool.get("inputSchema") or {})
            if self.executor is None:
                return {
                    "code": constants.RUN_LEGACY,
                    "stdout": b"",
                    "stderr": b"no executor wired; use `catamount tool-run`",
                }
            result = self.executor.call(ref.server, tool["name"], arguments)
            payload = _render_result(result, pretty=pretty)
            return payload

    # -- search 脚本 -----------------------------------------------------
    def search(self, needle: str, *, scope: tuple[str, ...] = ("tools", "resources", "skills"),
               case_sensitive: bool = False) -> list[str]:
        with self.stats.wrap("search"):
            needle_cmp = needle if case_sensitive else needle.lower()
            out: list[str] = []
            for path, kind, node in self.ns.walk():
                if kind != "file":
                    continue
                top = path.split("/")[0]
                if top not in scope and not (top in [s for s in self.catalog.servers()]):
                    if top not in scope:
                        continue
                hay = (path + " " + json.dumps(node["ref"], ensure_ascii=False, default=str))
                if not case_sensitive:
                    hay = hay.lower()
                if needle_cmp in hay:
                    if node["kind"] == "skill_file":
                        out.append(path if path.endswith("SKILL.md") else path)
                    else:
                        out.append(path)
            return sorted(set(out))

    # -- 生命周期 --------------------------------------------------------
    def unmount(self) -> dict:
        drained = self.handles.drain()
        return {
            "closed_handles": drained,
            "uptime_s": round(time.time() - self.mounted_at, 3),
            "inodes": self.inodes.count(),
        }

    def summary(self) -> dict:
        return {
            "root": self.root,
            "named": self.ns.named_mount,
            "catalog": self.catalog.counts(),
            "namespace": self.ns.stats(),
            "inodes": self.inodes.count(),
            "handles": self.handles.as_dict(),
            "stats": self.stats.as_dict(),
            "jobs": self.jobs.stats(),
        }

    def digest(self) -> str:
        rows = [f"{p}\t{k}" for p, k, _ in self.ns.walk()]
        return hashlib.sha256("\n".join(rows).encode("utf-8")).hexdigest()[:16]

    def ls(self, path: str = "", *, long: bool = False) -> list[str]:
        names = self.readdir(path)
        out = []
        for name in names:
            if name in (".", ".."):
                out.append(name + "/" if long else name)
                continue
            sub = normalize(f"{path}/{name}" if path else name)
            inode = self.getattr(sub)
            if long:
                out.append(inode.ls_line(name))
            else:
                out.append(name + ("/" if inode.is_dir else ""))
        return out

    # -- 不支持的写操作 --------------------------------------------------
    def write(self, path: str, data: bytes) -> None:
        readonly(path, "write")

    def create(self, path: str) -> None:
        readonly(path, "create")

    def unlink(self, path: str) -> None:
        readonly(path, "unlink")

    def mkdir(self, path: str) -> None:
        readonly(path, "mkdir")

    def rmdir(self, path: str) -> None:
        readonly(path, "rmdir")

    def rename(self, old: str, new: str) -> None:
        readonly(old, "rename")

    def chmod(self, path: str, mode: int) -> None:
        readonly(path, "chmod")

    def truncate(self, path: str, size: int) -> None:
        readonly(path, "truncate")


def _render_result(result: dict, *, pretty: bool) -> dict:
    """按 mcpfs 的输出选择规则渲染：structuredContent 优先，单文本块裸打。"""
    if result.get("isError"):
        text = _first_text(result) or "tool returned isError"
        return {"code": constants.RUN_TOOL_ERROR,
                "stdout": b"",
                "stderr": json.dumps({"error": text}, ensure_ascii=False).encode("utf-8")}
    if "structuredContent" in result:
        body = _dump_json(result["structuredContent"], pretty)
        return {"code": constants.RUN_OK, "stdout": body, "stderr": b""}
    content = result.get("content") or []
    if len(content) == 1 and content[0].get("type") == "text" and not content[0].get("annotations"):
        text = content[0].get("text", "")
        return {"code": constants.RUN_VERBATIM_TEXT,
                "stdout": text.encode("utf-8"), "stderr": b""}
    if content and all(c.get("type") == "text" for c in content):
        joined = "\n".join(c.get("text", "") for c in content)
        return {"code": constants.RUN_VERBATIM_TEXT,
                "stdout": joined.encode("utf-8"), "stderr": b""}
    body = _dump_json(content, pretty)
    return {"code": constants.RUN_OK, "stdout": body, "stderr": b""}


def _first_text(result: dict) -> str:
    for item in result.get("content") or []:
        if item.get("type") == "text":
            return item.get("text", "")
    return ""


def _dump_json(value, pretty: bool) -> bytes:
    if pretty:
        text = json.dumps(value, ensure_ascii=False, indent=2)
    else:
        text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return (text + "\n").encode("utf-8")


def mount(catalog=None, namespace=None, *, config: dict | None = None, executor=None,
          cache=None) -> Mount:
    """便捷入口：不传 namespace 时按 catalog 自动投影（命名挂载由 config 决定）。"""
    from ..namespace.layout import build_paths
    from .refresh_bridge import CacheBridge

    cfg = config or {}
    named = bool(cfg.get("mount", {}).get("named", False))
    if catalog is None:
        from ..catalog.builder import Catalog

        catalog = Catalog()
    if namespace is None:
        namespace = build_paths(catalog, named_mount=named)
    if cache is None:
        cache = CacheBridge()
    return Mount(catalog, namespace, config=cfg, executor=executor, cache=cache)


__all__ = ["Mount", "mount"]
