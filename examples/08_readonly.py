# -*- coding: utf-8 -*-
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

"""只读：四种写操作都必须 EROFS，绝不能 EIO。

    python examples/08_readonly.py
"""
import sys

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

    ops = [
        ("write", lambda: mount.write("tools/fetch_page", b"1")),
        ("unlink", lambda: mount.unlink("tools/fetch_page")),
        ("mkdir", lambda: mount.mkdir("newdir")),
        ("rename", lambda: mount.rename("tools/fetch_page", "tools/x")),
    ]
    bad = 0
    for name, fn in ops:
        try:
            fn()
        except Exception as exc:  # noqa: BLE001
            # OsError.name 是 errno 的符号名（EROFS / ENOENT / EACCES）
            err = getattr(exc, "name", "") or type(exc).__name__
            ok = err == "EROFS"
            if not ok:
                bad += 1
            print(f"{'✔' if ok else '✘'} {name:<7} → {err}")
        else:
            bad += 1
            print(f"✘ {name:<7} → 没报错（应为 EROFS）")

    print()
    if bad:
        print(f"{bad} 项不符合预期")
        print("注意：EIO 也算失败。EIO 让 agent 以为可以重试，白烧好几轮；")
        print("     EROFS 才会让它立刻换策略（比如写 /tmp）。")
    else:
        print("4/4 全部 EROFS ✔")
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
