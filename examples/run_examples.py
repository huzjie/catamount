#!/usr/bin/env python
"""依次执行 examples/ 下全部示例，任一失败即以非零码退出。

用法:
    python examples/run_examples.py            # 跑全部
    python examples/run_examples.py 03 10      # 只跑编号以 03、10 开头的
    python examples/run_examples.py --list     # 只列不跑

设计要点:
- 每个示例是独立子进程，互不污染 sys.modules / 全局状态
- 独立超时（默认 120s），防止某个示例挂死拖住整条 CI
- 汇总表 + 失败示例的 stderr 尾部，便于定位
- 退出码: 0 全通过 / 1 有失败
"""
from __future__ import annotations

import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TIMEOUT = 120


def discover() -> list[str]:
    names = [
        n for n in os.listdir(HERE)
        if n.endswith(".py") and not n.startswith("_") and n != "run_examples.py"
    ]
    return sorted(names)


def run_one(name: str) -> tuple[bool, float, str]:
    path = os.path.join(HERE, name)
    env = dict(os.environ)
    # 让示例里 `import catamount` 能找到包（即使示例没自己插 sys.path）
    env["PYTHONPATH"] = ROOT + os.pathsep + env.get("PYTHONPATH", "")
    started = time.time()
    try:
        proc = subprocess.run(
            [sys.executable, path],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        return False, float(TIMEOUT), f"超时（>{TIMEOUT}s）"
    elapsed = (time.time() - started) * 1000
    if proc.returncode == 0:
        return True, elapsed, ""
    tail = (proc.stdout + proc.stderr).strip().splitlines()
    return False, elapsed, "\n".join(tail[-12:])


def main(argv: list[str]) -> int:
    names = discover()
    if "--list" in argv:
        for n in names:
            print(n)
        return 0

    picks = [a for a in argv if not a.startswith("-")]
    if picks:
        names = [n for n in names if any(n.startswith(p) for p in picks)]
        if not names:
            print(f"没有匹配 {picks} 的示例", file=sys.stderr)
            return 1

    print(f"跑 {len(names)} 个示例（PYTHONPATH={ROOT}）\n")
    results: list[tuple[str, bool, float, str]] = []
    for name in names:
        ok, ms, detail = run_one(name)
        mark = "✅" if ok else "❌"
        print(f"{mark} {name:<28s} {ms:8.1f} ms")
        if not ok:
            for line in detail.splitlines():
                print(f"      {line}")
        results.append((name, ok, ms, detail))

    passed = sum(1 for _, ok, _, _ in results if ok)
    total_ms = sum(ms for _, _, ms, _ in results)
    print(f"\n通过 {passed}/{len(results)}  合计 {total_ms:.0f} ms")

    failed = [n for n, ok, _, _ in results if not ok]
    if failed:
        print(f"失败: {', '.join(failed)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
