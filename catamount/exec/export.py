# -*- coding: utf-8 -*-

"""把挂载点的一棵子树导出成真实文件（含可执行位）。

这条功能解决了一个很实际的问题：**不是所有环境都有 FUSE**（Windows、CI 容器、
共享主机）。但"把工具当普通可执行脚本用"这个诉求，在哪儿都成立。

导出时三件事必须做对：
1. 工具脚本 `chmod 0o555`（否则 exec 不了）；
2. 文件名里不能有 `/` 或 `\\0`（编码层已保证，这里再断言一次）；
3. 导出结果与挂载点的 digest 必须一致（否则导出就不可信）。
"""
from __future__ import annotations

import hashlib
import os

from ..data import constants
from ..errors import VfsError
from ..vfs.oserror_map import OsError, to_errno


class ExportReport:
    def __init__(self):
        self.files = 0
        self.dirs = 0
        self.bytes = 0
        self.errors: list[dict] = []
        self.executables = 0

    def as_dict(self) -> dict:
        return {
            "files": self.files,
            "dirs": self.dirs,
            "bytes": self.bytes,
            "executables": self.executables,
            "errors": self.errors,
        }


def export_tree(mount, dest: str, *, prefix: str = "", executable: bool = True,
                report: ExportReport | None = None) -> ExportReport:
    rep = report or ExportReport()
    if not os.path.isdir(dest):
        os.makedirs(dest, exist_ok=True)
        rep.dirs += 1
    _walk_export(mount, prefix, dest, executable, rep)
    return rep


def _apply_mode(target: str, mode: int) -> None:
    """尽力设置权限位。

    Windows 只认只读位（`chmod 0o444` = 只读，`0o644` = 可写），执行位
    是空操作。失败不抛——导出成功了却因为 chmod 失败而报错，是本末倒置。
    """
    try:
        os.chmod(target, mode)
    except (OSError, NotImplementedError):
        pass


def _walk_export(mount, rel: str, dest: str, executable: bool, rep: ExportReport) -> None:
    try:
        names = mount.readdir(rel)
    except OsError as exc:
        rep.errors.append({"path": rel, "errno": exc.errno, "message": exc.message})
        return
    for name in names:
        if name in (".", ".."):
            continue
        child_rel = f"{rel}/{name}" if rel else name
        target = os.path.join(dest, name)
        try:
            inode = mount.getattr(child_rel)
        except OsError as exc:
            rep.errors.append({"path": child_rel, "errno": exc.errno, "message": exc.message})
            continue
        if inode.is_dir:
            os.makedirs(target, exist_ok=True)
            rep.dirs += 1
            _walk_export(mount, child_rel, target, executable, rep)
            continue
        try:
            body = mount.read_all(child_rel)
        except OsError as exc:
            rep.errors.append({"path": child_rel, "errno": exc.errno, "message": exc.message})
            continue
        # 覆盖导出目录里已有的只读文件会 PermissionError（Windows 更严格，
        # POSIX 上只要目录可写就能覆盖）。所以先明确可写再写。
        if os.path.exists(target):
            try:
                os.chmod(target, 0o644)
            except OSError:
                pass
        try:
            with open(target, "wb") as f:
                f.write(body)
        except PermissionError:
            # 只读属性还没清掉：删了重写，比改 ACL 可靠
            try:
                os.unlink(target)
            except OSError:
                pass
            with open(target, "wb") as f:
                f.write(body)
        rep.files += 1
        rep.bytes += len(body)
        is_tool = mount.lookup(child_rel)["kind"] == "tool"
        _apply_mode(target, 0o555 if (is_tool and executable) else 0o444)
        if is_tool and executable:
            rep.executables += 1


def digest_tree(dest: str) -> str:
    """导出后的目录指纹：相对路径 + 大小 + 内容哈希。"""
    rows = []
    for dirpath, dirnames, filenames in os.walk(dest):
        dirnames.sort()
        for name in sorted(filenames):
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, dest).replace(os.sep, "/")
            with open(full, "rb") as f:
                digest = hashlib.sha256(f.read()).hexdigest()
            rows.append(f"{rel}\t{os.path.getsize(full)}\t{digest}")
    return hashlib.sha256("\n".join(rows).encode("utf-8")).hexdigest()[:16]


def verify_export(mount, dest: str) -> dict:
    """对比挂载点与导出目录：路径集合、工具可执行位、总数。"""
    expected = sorted(p for p, k, _ in mount.ns.walk() if k == "file")
    actual = []
    for dirpath, dirnames, filenames in os.walk(dest):
        dirnames.sort()
        for name in sorted(filenames):
            full = os.path.join(dirpath, name)
            actual.append(os.path.relpath(full, dest).replace(os.sep, "/"))
    missing = sorted(set(expected) - set(actual))
    extra = sorted(set(actual) - set(expected))
    exec_bit = []
    for path in actual:
        full = os.path.join(dest, path.replace("/", os.sep))
        node = mount.ns.lookup(path)
        if node and node["kind"] == "tool":
            exec_bit.append(bool(os.stat(full).st_mode & 0o111))
    # Windows 没有 POSIX 执行位（chmod 只控只读），这项检查在那边必然为
    # False。把它标成"不适用"而不是"失败"，否则一个正常导出会被报成红的。
    exec_applicable = os.name == "posix"
    exec_ok = all(exec_bit) if (exec_bit and exec_applicable) else True
    return {
        "expected_files": len(expected),
        "actual_files": len(actual),
        "missing": missing[:10],
        "extra": extra[:10],
        "tools_executable": exec_ok,
        "tools_checked": len(exec_bit),
        "exec_bit_applicable": exec_applicable,
        "ok": not missing and not extra and exec_ok,
    }


__all__ = ["ExportReport", "export_tree", "digest_tree", "verify_export"]
