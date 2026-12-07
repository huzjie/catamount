# -*- coding: utf-8 -*-

#!/usr/bin/env python
"""按顺序跑 examples/*.py，报告每个的退出码。

    python scripts/run_examples.py
    python scripts/run_examples.py 03 07      # 只跑这两个

示例是"能被真的执行"的文档。跑不通就说明代码坏了或者示例过期了，
两种都必须修。
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"


def discover(prefixes: list[str]) -> list[Path]:
    files = sorted(EXAMPLES.glob("[0-9][0-9]_*.py"))
    if not prefixes:
        return files
    return [f for f in files if any(f.name.startswith(p) for p in prefixes)]


def main(argv: list[str]) -> int:
    if not EXAMPLES.is_dir():
        print(f"没有 examples/ 目录：{EXAMPLES}")
        return 1
    targets = discover(argv)
    if not targets:
        print("没有匹配的示例")
        return 1

    failed: list[tuple[str, int]] = []
    for path in targets:
        label = path.name
        proc = subprocess.run(
            [sys.executable, str(path)],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=180,
        )
        status = "OK  " if proc.returncode == 0 else "FAIL"
        print(f"[{status}] {label}")
        if proc.returncode != 0:
            failed.append((label, proc.returncode))
            tail = (proc.stderr or proc.stdout or "").strip().splitlines()[-12:]
            for line in tail:
                print(f"       {line}")

    print()
    print(f"{len(targets) - len(failed)}/{len(targets)} 通过")
    if failed:
        print("失败：")
        for label, code in failed:
            print(f"  - {label} (exit {code})")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
