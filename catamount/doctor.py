# -*- coding: utf-8 -*-

"""自检：8 项，每项都对应一个真实会坏的地方。

不检查"代码语法"（那是测试的事），只检查**运行时契约**：
编码规则是否还能自洽、预算是否够、帧协议是否还对齐、脚本是否可执行。
"""
from __future__ import annotations

import os
import tempfile

from . import __version__


def run_checks(config_path: str = "config.yaml") -> dict:
    checks: list[dict] = []
    warnings: list[str] = []

    def add(name: str, ok: bool, detail: str, hint: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail, "hint": hint})

    # 1. 版本与协议
    add("version", True, f"catamount {__version__} / mcp-2026-11")

    # 2. 命名编码自洽
    try:
        from .namespace.codec import decode_component, encode_component

        cases = {"a b": "a%20b", "..": "%2E%2E", "": "~empty", "100%": "100%25", "~x": "%7Ex"}
        bad = [k for k, v in cases.items() if encode_component(k) != v]
        add("namespace codec", not bad,
            f"{len(cases) - len(bad)}/{len(cases)} 条固定用例通过",
            "编码规则被改动；这会让已发布的路径失效" if bad else "")
        roundtrip = all(decode_component(encode_component(s)) == s
                        for s in ["a b", "..", "100%", "~x"])
        add("namespace roundtrip", roundtrip, "编解码可逆")
    except Exception as exc:  # noqa: BLE001
        add("namespace codec", False, f"{type(exc).__name__}: {exc}")

    # 3. 帧协议
    try:
        from .abi.frame import FRAME_BYTES, read_all, seal_append, split_frames
        from .abi.ioctl import ioctl_numbers

        payload = b'{"query":"x"}'
        frame = seal_append(payload)
        back, _ = read_all(split_frames(payload))
        nums = ioctl_numbers()
        add("abi frame", len(frame) == FRAME_BYTES and back == payload,
            f"{FRAME_BYTES}B 帧 / 往返 {len(back)}B")
        # 四段拼接：[31:30] dir | [29:16] size | [15:8] type | [7:0] nr
        # 方向段取值：0=_IOC_NONE  1=_IOC_WRITE  2=_IOC_READ  3=读写双向
        # 注意 1 是 WRITE 落在 bit30，2 是 READ 落在 bit31 —— 与直觉相反，
        # 这是 <asm-generic/ioctl.h> 的原始定义，期望值必须照抄：
        #   APPEND = _IOW('M',0x70,char[4096]) = (1<<30)|(4096<<16)|0x4d00|0x70 = 0x5000_4d70
        #   NEXT   = _IOR('M',0x72,char[4096]) = (2<<30)|(4096<<16)|0x4d00|0x72 = 0x9000_4d72
        #   RUN    = _IO ('M',0x71)            = 0x4d71
        add("abi ioctl numbers",
            nums["APPEND"] == 0x50004D70 and nums["NEXT"] == 0x90004D72
            and nums["RUN"] == 0x00004D71,
            f"APPEND=0x{nums['APPEND']:08x} RUN=0x{nums['RUN']:08x} "
            f"NEXT=0x{nums['NEXT']:08x}")
    except Exception as exc:  # noqa: BLE001
        add("abi frame", False, f"{type(exc).__name__}: {exc}")

    # 4. 脚本可执行 + 不可注入
    try:
        from .tools.compiler import compile_script

        tool = {"name": "echo_test", "description": "echo",
                "inputSchema": {"type": "object", "properties": {"v": {"type": "string"}}}}
        script = compile_script("demo", tool)
        shebang = script.startswith("#!/bin/bash")
        no_inject = "cat <<'CATAMOUNT_HELP_EOF'" in script
        add("tool script", shebang and no_inject,
            "shebang 正确 / heredoc 带引号 tag" if (shebang and no_inject) else "脚本模板异常",
            "heredoc tag 必须带引号，否则 help 里的 $(...) 会被执行" if not no_inject else "")
    except Exception as exc:  # noqa: BLE001
        add("tool script", False, f"{type(exc).__name__}: {exc}")

    # 5. 配置
    cfg = None
    try:
        from .config import load, validate

        cfg = load(config_path)
        problems = validate(cfg)
        add("config", not problems,
            f"{config_path}: {len(problems)} 个问题" if problems else f"{config_path}: OK",
            problems[0] if problems else "")
        for warn in problems:
            warnings.append(warn)
    except Exception as exc:  # noqa: BLE001
        add("config", False, f"{type(exc).__name__}: {exc}",
            "先跑 `catamount init` 生成一份可跑的配置")

    # 6. 发现 + 投影 + 读一次
    if cfg is not None:
        try:
            from .catalog.builder import build_catalog
            from .namespace.layout import build_paths
            from .util_session import _handler_factory
            from .vfs.mount import Mount

            cat = build_catalog(cfg["servers"], handler_factory=_handler_factory)
            ns = build_paths(cat, named_mount=bool(cfg["mount"]["named"]))
            mount = Mount(cat, ns, config=cfg)
            roots = mount.ls("")
            readable = [p for p, k, _ in ns.walk() if k == "file"][:1]
            body = mount.read_all(readable[0]) if readable else b""
            add("mount end-to-end", bool(roots),
                f"根 {len(roots)} 条 / 节点 {len(ns.by_node)} / "
                f"首个文件 {len(body)}B")
        except Exception as exc:  # noqa: BLE001
            add("mount end-to-end", False, f"{type(exc).__name__}: {exc}",
                "先跑 `catamount probe --server <name>` 看服务器返回")

    # 7. 预算
    try:
        from .data import constants

        add("budget headroom", constants.CATALOG_BUDGET_BYTES >= (16 << 20),
            f"catalog {constants.CATALOG_BUDGET_BYTES >> 20} MiB / "
            f"nodes {constants.MAX_PROJECTED_NODES}")
    except Exception as exc:  # noqa: BLE001
        add("budget headroom", False, str(exc))

    # 8. 临时目录可写（导出与回放都依赖它）
    try:
        with tempfile.NamedTemporaryFile(delete=True) as tmp:
            tmp.write(b"x")
        add("tmp writable", True, os.path.dirname(tempfile.gettempdir()))
    except Exception as exc:  # noqa: BLE001
        add("tmp writable", False, str(exc))

    passed = sum(1 for c in checks if c["ok"])
    return {
        "version": __version__,
        "checks": checks,
        "passed": passed,
        "total": len(checks),
        "warnings": warnings,
    }


__all__ = ["run_checks"]
