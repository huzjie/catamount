# -*- coding: utf-8 -*-
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

"""配置：加载全部预设并校验。

    python examples/15_config_load.py
"""
import os
import sys

from catamount.config import load, validate

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass

    cfg_dir = os.path.join(ROOT, "configs")
    files = sorted(f for f in os.listdir(cfg_dir) if f.endswith(".yaml"))
    bad = 0
    for name in files:
        path = os.path.join(cfg_dir, name)
        try:
            cfg = load(path)
            problems = validate(cfg)
        except Exception as exc:  # noqa: BLE001
            bad += 1
            print(f"✘ {name:<26} {type(exc).__name__}: {exc}")
            continue
        servers = [str(s.get("name", "?")) for s in cfg.get("servers") or []]
        if problems:
            bad += 1
            print(f"✘ {name:<26} {len(problems)} 个问题")
            for p in problems:
                print(f"    - {p}")
        else:
            print(f"✔ {name:<26} {len(servers)} 台：{', '.join(servers)}")
    print()
    print(f"{len(files) - bad}/{len(files)} 通过")
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
