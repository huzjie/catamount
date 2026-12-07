# -*- coding: utf-8 -*-

"""回放：把一次挂载的"操作序列"记下来，之后原样重放并比对 digest。

为什么需要它？因为挂载层的行为是**目录树**，而目录树很难用"断言某个值"
描述。把整棵树的形状压成一个 digest，然后"重放前后 digest 必须相同"，
就得到了一条成本极低、覆盖极广的回归测试。

记录格式（JSON Lines，一行一个操作）：

    {"op": "readdir", "path": "tools"}
    {"op": "read", "path": "resources/foo/a/b/c"}
    {"op": "exec", "path": "tools/search_docs", "argv": ["--query", "x"]}
"""
from __future__ import annotations

import hashlib
import json
import os


class Recorder:
    def __init__(self, path: str | None = None):
        self.path = path
        self.ops: list[dict] = []

    def record(self, op: str, **fields) -> None:
        entry = {"op": op}
        entry.update(fields)
        self.ops.append(entry)

    def save(self, path: str | None = None) -> str:
        target = path or self.path
        if not target:
            raise ValueError("no replay path")
        os.makedirs(os.path.dirname(os.path.abspath(target)) or ".", exist_ok=True)
        with open(target, "w", encoding="utf-8", newline="\n") as f:
            for entry in self.ops:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return target

    def digest(self) -> str:
        blob = json.dumps(self.ops, ensure_ascii=False, sort_keys=True).encode("utf-8")
        return hashlib.sha256(blob).hexdigest()[:16]


class Player:
    def __init__(self, mount):
        self.mount = mount
        self.results: list[dict] = []
        self.failures: list[dict] = []

    def play(self, ops: list[dict], *, strict: bool = True) -> dict:
        for idx, entry in enumerate(ops):
            op = entry.get("op")
            try:
                out = self._one(op, entry)
                self.results.append({"idx": idx, "op": op, "ok": True, "len": len(out)})
            except Exception as exc:  # noqa: BLE001 - 回放要把每次失败都记下来
                self.failures.append({"idx": idx, "op": op,
                                      "error": f"{type(exc).__name__}: {exc}"})
                if strict:
                    raise
        return self.summary()

    def _one(self, op: str, entry: dict) -> str:
        if op == "readdir":
            return "\n".join(self.mount.readdir(entry.get("path", "")))
        if op == "read":
            return self.mount.read_all(entry["path"]).decode("utf-8", "replace")
        if op == "getattr":
            return json.dumps(self.mount.getattr(entry["path"]).as_dict(), sort_keys=True)
        if op == "exec":
            res = self.mount.exec_tool(entry["path"], entry.get("argv") or [])
            return json.dumps(res.get("stdout", b"").decode("utf-8", "replace"))
        if op == "search":
            return "\n".join(self.mount.search(entry["needle"]))
        raise ValueError(f"unknown replay op: {op}")

    def summary(self) -> dict:
        return {
            "played": len(self.results),
            "failures": self.failures,
            "digest": hashlib.sha256(
                json.dumps(self.results, sort_keys=True).encode("utf-8")
            ).hexdigest()[:16],
        }


def load_ops(path: str) -> list[dict]:
    ops = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                ops.append(json.loads(line))
    return ops


def default_ops() -> list[dict]:
    """一套覆盖主要语义的操作序列，`make replay` 默认用它。"""
    return [
        {"op": "readdir", "path": ""},
        {"op": "readdir", "path": "tools"},
        {"op": "readdir", "path": "resources"},
        {"op": "read", "path": "resources/foo/a/b/c"},
        {"op": "read", "path": "resources/foo/a/b/~value"},
        {"op": "read", "path": "skills/demo/SKILL.md"},
        {"op": "search", "needle": "guide"},
    ]


__all__ = ["Recorder", "Player", "load_ops", "default_ops"]
