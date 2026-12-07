# -*- coding: utf-8 -*-

"""评测报告：markdown / json / tsv 三种。"""
from __future__ import annotations

import json


def as_json(result: dict) -> str:
    return json.dumps(result, ensure_ascii=False, indent=2)


def as_markdown(result: dict) -> str:
    lines = [
        f"# eval / {result['suite']}",
        "",
        f"- passed: **{result['passed']}/{result['total']}**",
        f"- elapsed: {result['elapsed_ms']} ms",
        "",
        "| task | ok | detail |",
        "|---|---|---|",
    ]
    for task in result["tasks"]:
        mark = "yes" if task["ok"] else "no"
        detail = task["detail"].replace("|", "\\|")
        lines.append(f"| {task['name']} | {mark} | {detail} |")
    return "\n".join(lines) + "\n"


def as_tsv(result: dict) -> str:
    rows = ["task\tok\tdetail"]
    for task in result["tasks"]:
        rows.append(f"{task['name']}\t{int(task['ok'])}\t{task['detail']}")
    return "\n".join(rows) + "\n"


def summary_line(result: dict) -> str:
    return (f"{result['suite']}: {result['passed']}/{result['total']} "
            f"in {result['elapsed_ms']} ms")


__all__ = ["as_json", "as_markdown", "as_tsv", "summary_line"]
