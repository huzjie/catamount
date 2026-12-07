# -*- coding: utf-8 -*-
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

"""VFS 统计：inode、硬链接组、路径深度分布。

    python examples/07_vfs_stats.py
"""
import sys
from collections import Counter

from catamount.catalog.builder import build_catalog
from catamount.data import fixtures
from catamount.namespace.layout import build_paths
from catamount.testkit.server import FixtureServer
from catamount.vfs.mount import Mount


def factory(spec):
    return FixtureServer(fixtures.get(spec.get("fixture", "docs"))).handle


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass

    cat = build_catalog([{"name": "docs", "transport": "memory", "fixture": "docs"}],
                        handler_factory=factory)
    mount = Mount(cat, build_paths(cat), config={"mount": {"named": False}})

    entries = [(p, k) for p, k, _ in mount.ns.walk()]
    kinds = Counter(k for _, k in entries)
    print(f"条目：{dict(kinds)}")
    print()

    by_ino: dict[int, list[str]] = {}
    for path, kind in entries:
        if kind != "file":
            continue
        ino = mount.getattr(path).ino
        by_ino.setdefault(ino, []).append(path)

    links = {ino: paths for ino, paths in by_ino.items() if len(paths) > 1}
    if links:
        print("硬链接组（同一 node → 同一 inode）：")
        for ino, paths in sorted(links.items()):
            print(f"  ino={ino}  nlink={len(paths)}")
            for p in paths:
                print(f"    {p}")
    else:
        print("无硬链接")
    print()

    depth = Counter(p.count("/") for p, k in entries if k == "file")
    print("文件路径深度分布：")
    for d in sorted(depth):
        print(f"  {d} 层：{depth[d]} 个")

    print()
    stats = mount.stats.as_dict() if hasattr(mount.stats, "as_dict") else {}
    if stats:
        print(f"统计：{stats}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
