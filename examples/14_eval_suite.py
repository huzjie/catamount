# -*- coding: utf-8 -*-
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

"""评测：跑一个套件并打印逐任务结果。

    python examples/14_eval_suite.py
    python examples/14_eval_suite.py naming
"""
import sys

from catamount.eval.run import SUITES, run_eval


def main(argv: list[str]) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass

    suite = argv[0] if argv else "core"
    if suite not in SUITES:
        print(f"未知套件 {suite!r}，可选：{', '.join(SUITES)}")
        return 2

    result = run_eval(config_path="config.yaml", suite=suite)
    print(f"套件 {suite}")
    print()
    for task in result["tasks"]:
        mark = "✔" if task["ok"] else "✘"
        print(f"{mark} {task['name']:<22} {task['detail']}")
    print()
    print(f"通过 {result['passed']}/{result['total']}  "
          f"用时 {result['elapsed_ms']:.1f} ms")
    return 0 if result["passed"] == result["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
