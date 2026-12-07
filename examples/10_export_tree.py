# -*- coding: utf-8 -*-
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

"""导出：把挂载结果写成一棵真实文件树，并校验 digest。

    python examples/10_export_tree.py
    python examples/10_export_tree.py /tmp/cm_out

产物目录：默认 ./artifacts/example_tree
"""
import os
import sys

from catamount.catalog.builder import build_catalog
from catamount.data import fixtures
from catamount.exec.export import digest_tree, export_tree, verify_export
from catamount.namespace.layout import build_paths
from catamount.testkit.server import FixtureServer
from catamount.vfs.mount import Mount


def factory(spec):
    return FixtureServer(fixtures.get(spec.get("fixture", "docs"))).handle


def main(argv: list[str]) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass

    out = argv[0] if argv else os.path.join("artifacts", "example_tree")

    cat = build_catalog([{"name": "docs", "transport": "memory", "fixture": "docs"}],
                        handler_factory=factory)
    mount = Mount(cat, build_paths(cat), config={"mount": {"named": False}})

    report = export_tree(mount, out)
    print(f"导出到 {os.path.abspath(out)}")
    print(f"  文件 {report.files} 个 / 目录 {report.dirs} 个 / 字节 {report.bytes}")
    print()

    check = verify_export(mount, out)
    print(f"校验：{'OK' if check.get('ok') else 'FAIL'}  {check}")
    print()

    digest = digest_tree(out)
    print(f"整树 digest：{digest}")
    print()
    print("前 8 个文件：")
    shown = 0
    for root, dirs, names in os.walk(out):
        dirs.sort()
        for f in sorted(names):
            if shown >= 8:
                break
            full = os.path.join(root, f)
            rel = os.path.relpath(full, out)
            print(f"  {rel:<46} {os.path.getsize(full):>6} B")
            shown += 1
        if shown >= 8:
            break
    return 0 if check.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
