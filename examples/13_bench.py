# -*- coding: utf-8 -*-
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

"""基准：4 个套件，报 build 与 lookup 的 p50 / p90 / p99。

    python examples/13_bench.py
"""
import sys

from catamount.bench.cases import load_suite, suite_names
from catamount.bench.run import run_bench


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass

    print(f"{'套件':<8} {'节点':>6} {'build ms':>10} "
          f"{'lookup p50':>12} {'p90':>10} {'p99':>10}")
    print("-" * 62)
    for name in suite_names():
        try:
            result = run_bench(load_suite(name), repeat=20)
        except Exception as exc:  # noqa: BLE001
            print(f"{name:<8} 失败：{type(exc).__name__}: {exc}")
            return 1
        d = result.as_dict()
        lk = d.get("lookup") or {}
        print(f"{name:<8} {d.get('nodes', 0):>6} {d.get('build_ms', 0):>10.2f} "
              f"{lk.get('p50', 0):>12.4f} {lk.get('p90', 0):>10.4f} {lk.get('p99', 0):>10.4f}")

    print()
    print("lookup 是 O(1) 字典查表，应该在微秒量级；")
    print("build 随节点数增长而 lookup 不变，说明分层是对的。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
