# -*- coding: utf-8 -*-

#!/usr/bin/env python
"""加载 configs/ 下所有 YAML，报告每个的校验结果。

    python scripts/check_configs.py
    python scripts/check_configs.py --json

为什么要单独一个脚本：`make` 里写 shell 循环不好跨平台（Windows 的
Git Bash 和 PowerShell 行为不同），Python 一键搞定。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from catamount.config import load, validate  # noqa: E402


def main(argv: list[str]) -> int:
    as_json = "--json" in argv
    files = sorted((ROOT / "configs").glob("*.yaml"))
    if not files:
        print("configs/ 下没有 yaml")
        return 1

    results = []
    for path in files:
        rel = path.relative_to(ROOT).as_posix()
        try:
            cfg = load(str(path))
            problems = validate(cfg)
        except Exception as exc:  # noqa: BLE001
            results.append({"file": rel, "ok": False,
                            "problems": [f"{type(exc).__name__}: {exc}"]})
            continue
        servers = [str(s.get("name", "?")) for s in cfg.get("servers") or []]
        results.append({"file": rel, "ok": not problems, "servers": servers,
                        "problems": problems})

    if as_json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        width = max(len(r["file"]) for r in results)
        for r in results:
            mark = "OK  " if r["ok"] else "FAIL"
            extra = ""
            if r.get("servers"):
                extra = f"  servers={','.join(r['servers'])}"
            print(f"{mark} {r['file']:<{width}}{extra}")
            for p in r.get("problems") or []:
                print(f"       - {p}")

    bad = [r for r in results if not r["ok"]]
    if not as_json:
        print()
        print(f"{len(results) - len(bad)}/{len(results)} 通过")
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
