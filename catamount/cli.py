# -*- coding: utf-8 -*-

"""命令行入口。所有子命令都在这里注册，实现分散在各模块。

设计纪律：**任何失败都必须打印 `CODE: 消息` + 缩进一行的 hint + 非零退出码**。
用户不该为了搞清楚"为什么挂不上"去读源码。
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from . import __version__
from .config import dump, load, validate
from .errors import CatamountError
from .vfs.oserror_map import OsError


def _print_json(obj, pretty: bool = True) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2 if pretty else None))


def _fail(exc: BaseException) -> int:
    if isinstance(exc, OsError):
        print(f"❌ {exc}", file=sys.stderr)
        if exc.hint:
            print(f"   → {exc.hint}", file=sys.stderr)
        return 1
    if isinstance(exc, CatamountError):
        print(f"❌ {exc}", file=sys.stderr)
        if exc.hint:
            print(f"   → {exc.hint}", file=sys.stderr)
        return 1
    print(f"❌ E_INTERNAL: {type(exc).__name__}: {exc}", file=sys.stderr)
    print("   → 这是一个 bug；请附上 `catamount doctor --json` 的输出开 issue", file=sys.stderr)
    return 3


# --------------------------------------------------------------------------- #
# 各子命令
# --------------------------------------------------------------------------- #
def cmd_version(args) -> int:
    from .version import version_string

    if args.json:
        _print_json({"version": __version__, "protocol": "mcp-2026-11"})
    else:
        print(version_string())
    return 0


def cmd_init(args) -> int:
    from .config import DEFAULT_SPEC

    target = args.path
    if os.path.exists(target) and not args.force:
        print(f"❌ {target} 已存在；用 --force 覆盖", file=sys.stderr)
        return 1
    with open(target, "w", encoding="utf-8", newline="\n") as f:
        f.write("# catamount mount config\n")
        f.write(dump(DEFAULT_SPEC))
    print(f"✅ 已写入 {target}")
    print("   下一步：catamount mount --dry-run --config " + target)
    return 0


def cmd_config(args) -> int:
    cfg = load(args.config)
    if args.show == "defaults":
        from .config import DEFAULT_SPEC

        print(dump(DEFAULT_SPEC))
        return 0
    problems = validate(cfg)
    # --validate：只报结论，一行。脚本批量验配置时用它，
    # 免得 13 个预设各刷一屏 YAML。
    if getattr(args, "validate", False):
        if problems:
            print(f"{args.config}: FAIL ({len(problems)} 个问题)")
            for p in problems:
                print(f"   - {p}")
            return 1
        servers = cfg.get("servers") or []
        names = ", ".join(str(s.get("name", "?")) for s in servers[:6])
        more = "" if len(servers) <= 6 else f" …+{len(servers) - 6}"
        print(f"{args.config}: OK（{len(servers)} 台服务器：{names}{more}）")
        return 0
    if args.json:
        _print_json({"config": cfg, "problems": problems})
        return 0 if not problems else 1
    print(dump(cfg))
    if problems:
        print("⚠️  校验问题：", file=sys.stderr)
        for p in problems:
            print(f"   - {p}", file=sys.stderr)
        return 1
    return 0


def cmd_mount(args) -> int:
    from .catalog.builder import build_catalog
    from .exec.executor import Executor
    from .namespace.layout import build_paths
    from .vfs.mount import Mount

    cfg = load(args.config)
    problems = validate(cfg)
    if problems:
        for p in problems:
            print(f"❌ {p}", file=sys.stderr)
        return 1

    def factory(spec):
        from .data import fixtures
        from .testkit.server import FixtureServer

        return FixtureServer(fixtures.get(spec.get("fixture", "docs"))).handle

    cat = build_catalog(cfg["servers"], handler_factory=factory)
    named = bool(cfg["mount"]["named"])
    ns = build_paths(cat, named_mount=named)
    executor = Executor(cfg["servers"], handler_factory=factory)
    mount = Mount(cat, ns, config=cfg, executor=executor)

    if args.dry_run:
        rows = [{"path": p, "kind": k} for p, k, _ in ns.walk()]
        if args.json:
            _print_json({"mount": mount.summary(), "entries": rows})
        else:
            print(f"📂 挂载点预览（{len(rows)} 条）")
            for row in rows:
                mark = "/" if row["kind"] == "dir" else ""
                print(f"   {row['path']}{mark}")
            print()
            print(f"catalog digest: {cat.digest()}   namespace digest: {mount.digest()}")
        return 0

    if args.export:
        from .exec.export import export_tree, verify_export

        rep = export_tree(mount, args.export)
        check = verify_export(mount, args.export)
        out = {"export": rep.as_dict(), "verify": check}
        if args.json:
            _print_json(out)
        else:
            print(f"✅ 已导出 {rep.files} 个文件 / {rep.dirs} 个目录 / {rep.bytes} 字节")
            print(f"   可执行脚本 {rep.executables} 个")
            print(f"   校验: {'通过' if check['ok'] else '有差异'} ({check['actual_files']} 文件)")
        return 0 if check["ok"] else 1

    if args.json:
        _print_json(mount.summary())
    else:
        s = mount.summary()
        print(f"✅ 挂载成功（{s['catalog']['servers']} 服务器 / {s['inodes']} inode）")
        print(f"   catalog: {s['catalog']['tools']} 工具, {s['catalog']['resources']} 资源, "
              f"{s['catalog']['skills']} 技能")
        print(f"   预算: 节点 {s['catalog']['nodes']} / 字节账见 --json")
    executor.close()
    return 0


def cmd_ls(args) -> int:
    from .util_session import open_mount

    with open_mount(args.config) as mount:
        lines = mount.ls(args.path or "", long=args.long)
        for line in lines:
            print(line)
    return 0


def cmd_cat(args) -> int:
    from .util_session import open_mount

    with open_mount(args.config) as mount:
        data = mount.read_all(args.path)
        sys.stdout.buffer.write(data)
    return 0


def cmd_search(args) -> int:
    from .util_session import open_mount

    scope = tuple(args.scope or ("tools", "resources", "skills"))
    with open_mount(args.config) as mount:
        hits = mount.search(args.needle, scope=scope, case_sensitive=args.case_sensitive)
    if args.json:
        _print_json({"needle": args.needle, "hits": hits})
        return 0 if hits else 1
    if not hits:
        print(f"（没有匹配 {args.needle!r}）", file=sys.stderr)
        return 1
    for hit in hits:
        print(hit)
    return 0


def cmd_tool_run(args) -> int:
    from .exec import runner

    cfg = load(args.config)
    return runner.main(cfg, args.rest)


def cmd_search_run(args) -> int:
    """`search` 脚本的后端：读 catalog 快照并在本地匹配。"""
    from .exec.search_script import match, scope_of
    from .util_session import open_mount

    scope = []
    case = False
    needle = None
    for tok in args.rest:
        if tok in ("--tools",):
            scope.append("tools")
        elif tok in ("--resources",):
            scope.append("resources")
        elif tok in ("--skills",):
            scope.append("skills")
        elif tok in ("-i", "--ignore-case"):
            case = False
        elif tok.startswith("-"):
            continue
        else:
            needle = tok
    if needle is None:
        print("usage: search [--tools] [--resources] [--skills] [-i] <needle>", file=sys.stderr)
        return 2
    with open_mount(args.config) as mount:
        hits = []
        for path, kind, node in mount.ns.walk():
            if kind != "file":
                continue
            if scope and scope_of(path) not in scope:
                continue
            if match(path, node, needle, case_sensitive=case):
                hits.append(path)
    for hit in sorted(set(hits)):
        print(hit)
    return 0 if hits else 1


def cmd_prompt(args) -> int:
    from .obs.prompt_audit import audit_runtime_prompt, render_runtime_prompt

    text = render_runtime_prompt()
    report = audit_runtime_prompt(text)
    if args.json:
        _print_json({"prompt": text if args.show else "(hidden)", "audit": report})
        return 0
    if args.show:
        print(text)
        print("-" * 60)
    print(f"词数 {report['words']} 字符 {report['chars']} 预算 {report['budget_words']}")
    print(f"契约覆盖: {report['contracts_present']}/{report['contracts_total']}")
    print(f"verdict: {report['verdict']}")
    for note in report["notes"]:
        print(f"   - {note}")
    return 0


def cmd_manifest(args) -> int:
    from .util_session import open_mount

    with open_mount(args.config) as mount:
        rows = []
        for path, kind, node in mount.ns.walk():
            if kind == "file":
                rows.append({"path": path, "kind": node["kind"],
                             "node_id": node["id"]})
        _print_json({"entries": rows, "digest": mount.digest()})
    return 0


def cmd_bench(args) -> int:
    from .bench.run import run_all

    results = run_all(args.suites or None)
    payload = [r.as_dict() for r in results]
    if args.json:
        _print_json(payload)
        return 0
    print(f"{'suite':10s} {'build_ms':>9s} {'nodes':>6s} {'lookup p50':>11s} "
          f"{'readdir p50':>12s} {'read p50':>9s}")
    for row in payload:
        print(f"{row['suite']:10s} {row['build_ms']:9.3f} {row['nodes']:6d} "
              f"{row['lookup'].get('p50', 0):11.4f} {row['readdir'].get('p50', 0):12.4f} "
              f"{row['read'].get('p50', 0):9.4f}")
    return 0


def cmd_doctor(args) -> int:
    from .doctor import run_checks

    report = run_checks(args.config)
    if args.json:
        _print_json(report)
    else:
        print(f"catamount doctor — {report['passed']}/{report['total']} 项通过\n")
        for item in report["checks"]:
            mark = "✅" if item["ok"] else "❌"
            print(f"{mark} {item['name']:28s} {item['detail']}")
            if item.get("hint"):
                print(f"     → {item['hint']}")
        if report["warnings"]:
            print("\n⚠️  警告：")
            for warn in report["warnings"]:
                print(f"   - {warn}")
    return 0 if report["passed"] == report["total"] else 1


def cmd_serve(args) -> int:
    from .obs.http import serve

    cfg = load(args.config)
    return serve(cfg, host=args.host, port=args.port, once=args.once)


def cmd_stats(args) -> int:
    from .util_session import open_mount

    with open_mount(args.config) as mount:
        _print_json(mount.summary())
    return 0


def cmd_replay(args) -> int:
    from .exec.replay import Player, default_ops, load_ops
    from .util_session import open_mount

    ops = load_ops(args.file) if args.file else default_ops()
    with open_mount(args.config) as mount:
        result = Player(mount).play(ops, strict=not args.lenient)
        result["mount_digest"] = mount.digest()
    if args.json:
        _print_json(result)
    else:
        print(f"重放 {result['played']} 个操作，失败 {len(result['failures'])}")
        print(f"   replay digest: {result['digest']}")
        print(f"   mount  digest: {result['mount_digest']}")
        for fail in result["failures"]:
            print(f"   ❌ [{fail['idx']}] {fail['op']}: {fail['error']}")
    return 0 if not result["failures"] else 1


def cmd_probe(args) -> int:
    from .obs.probe import probe

    cfg = load(args.config)
    report = probe(cfg, args.server)
    if args.json:
        _print_json(report)
    else:
        print(f"服务器 {report['name']} — {report['protocolVersion']}")
        print(f"   能力: {', '.join(report['capabilities']) or '(none)'}")
        print(f"   工具 {len(report['tools'])} / 资源 {len(report['resources'])} / "
              f"技能 {len(report['skills'])}")
        print(f"   握手 {report['handshake_ms']:.2f} ms，目录 {report['discovery_ms']:.2f} ms")
        if report["warnings"]:
            for warn in report["warnings"]:
                print(f"   ⚠️  {warn}")
    return 0


def cmd_abi(args) -> int:
    from .abi.ioctl import build_append_frame, ioctl_numbers

    if args.arg_cmd == "numbers":
        _print_json(ioctl_numbers())
        return 0
    if args.arg_cmd == "frame":
        _print_json(build_append_frame(b"x" * args.size))
        return 0
    if args.arg_cmd == "simulate":
        from .abi.simulator import simulate

        _print_json(simulate(rounds=args.rounds))
        return 0
    return 2


def cmd_export(args) -> int:
    from .exec.export import export_tree, verify_export
    from .util_session import open_mount

    with open_mount(args.config) as mount:
        rep = export_tree(mount, args.dest)
        check = verify_export(mount, args.dest)
    print(f"✅ {rep.files} 文件 / {rep.executables} 可执行 / {rep.bytes} 字节 → {args.dest}")
    print(f"   校验 {'通过' if check['ok'] else '失败'}")
    for err in rep.errors[:5]:
        print(f"   ❌ {err['path']}: {err['message']}")
    return 0 if check["ok"] else 1


def cmd_eval(args) -> int:
    from .eval.run import run_eval

    result = run_eval(args.config, suite=args.suite, seeds=args.seeds)
    if args.json:
        _print_json(result)
    else:
        print(f"评测 {result['suite']} — {len(result['tasks'])} 个任务")
        for task in result["tasks"]:
            mark = "✅" if task["ok"] else "❌"
            print(f"{mark} {task['name']:34s} {task['detail']}")
        print(f"\n通过 {result['passed']}/{result['total']}  用时 {result['elapsed_ms']:.1f} ms")
    return 0 if result["passed"] == result["total"] else 1


# --------------------------------------------------------------------------- #
# 解析器
# --------------------------------------------------------------------------- #
def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="catamount",
        description="把 MCP 服务器挂成只读文件系统（零依赖，纯 Python）",
    )
    ap.add_argument("--config", default="config.yaml", help="配置文件路径")
    sub = ap.add_subparsers(dest="cmd")

    p = sub.add_parser("version", help="打印版本")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_version)

    p = sub.add_parser("init", help="生成默认配置")
    p.add_argument("path", nargs="?", default="config.yaml")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("config", help="打印/校验配置")
    p.add_argument("--json", action="store_true")
    p.add_argument("--show", default="current", choices=["current", "defaults"])
    p.add_argument("--validate", action="store_true",
                   help="只报结论（一行），适合脚本批量验配置")
    p.set_defaults(func=cmd_config)

    p = sub.add_parser("mount", help="执行发现并（可选）导出")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--json", action="store_true")
    p.add_argument("--export", nargs="?", const="", default=None,
                   help="导出到目录（省略值为 ./export）")
    p.set_defaults(func=cmd_mount)

    p = sub.add_parser("ls", help="列目录")
    p.add_argument("path", nargs="?", default="")
    p.add_argument("-l", "--long", action="store_true")
    p.set_defaults(func=cmd_ls)

    p = sub.add_parser("cat", help="打印文件")
    p.add_argument("path")
    p.set_defaults(func=cmd_cat)

    p = sub.add_parser("search", help="在 catalog 里检索")
    p.add_argument("needle")
    p.add_argument("--scope", nargs="*")
    p.add_argument("-i", "--case-sensitive", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_search)

    p = sub.add_parser("tool-run", help="执行一个工具（脚本 helper）")
    p.add_argument("rest", nargs=argparse.REMAINDER)
    p.set_defaults(func=cmd_tool_run)

    p = sub.add_parser("search-run", help="search 脚本的 helper")
    p.add_argument("rest", nargs=argparse.REMAINDER)
    p.set_defaults(func=cmd_search_run)

    p = sub.add_parser("prompt", help="打印运行时提示词并审计")
    p.add_argument("--show", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_prompt)

    p = sub.add_parser("manifest", help="输出完整挂载清单")
    p.set_defaults(func=cmd_manifest)

    p = sub.add_parser("bench", help="跑基准")
    p.add_argument("--suites", nargs="*")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_bench)

    p = sub.add_parser("doctor", help="自检")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_doctor)

    p = sub.add_parser("serve", help="起 HTTP 控制面")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8770)
    p.add_argument("--once", action="store_true", help="处理一次 /health 后退出（测试用）")
    p.set_defaults(func=cmd_serve)

    p = sub.add_parser("stats", help="挂载统计")
    p.set_defaults(func=cmd_stats)

    p = sub.add_parser("replay", help="回放操作序列并比对 digest")
    p.add_argument("--file")
    p.add_argument("--json", action="store_true")
    p.add_argument("--lenient", action="store_true")
    p.set_defaults(func=cmd_replay)

    p = sub.add_parser("probe", help="探测一台服务器的原始返回")
    p.add_argument("--server")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_probe)

    p = sub.add_parser("abi", help="ioctl 帧协议诊断")
    p.add_argument("arg_cmd", nargs="?", default="numbers",
                   choices=["numbers", "frame", "simulate"])
    p.add_argument("--size", type=int, default=128)
    p.add_argument("--rounds", type=int, default=200)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_abi)

    p = sub.add_parser("export", help="导出成真实文件")
    p.add_argument("dest")
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("eval", help="跑评测套件")
    p.add_argument("--suite", default="smoke")
    p.add_argument("--seeds", type=int, nargs="*")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_eval)

    return ap


def main(argv: list[str] | None = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    if not getattr(args, "cmd", None):
        ap.print_help()
        return 0
    try:
        return int(args.func(args) or 0)
    except KeyboardInterrupt:
        print("\n已中断", file=sys.stderr)
        return 130
    except BaseException as exc:  # noqa: BLE001 - 顶层兜底，统一成可读错误
        if isinstance(exc, SystemExit):
            raise
        return _fail(exc)


__all__ = ["main", "build_parser"]
