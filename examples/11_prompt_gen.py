# -*- coding: utf-8 -*-
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

"""提示词：渲染运行时提示词，并做契约审计。

    python examples/11_prompt_gen.py

`audit_runtime_prompt` 检查 `CONTRACTS` 里每条约定是否在提示词中出现
（"只读"、"EROFS"、8 MiB 上限等）。缺一条就说明提示词与实现脱节了——
这类脱节不会报错，只会让 agent 在边界上撞墙。
"""
from catamount.obs.prompt_audit import (
    BUDGET_WORDS,
    CONTRACTS,
    audit_runtime_prompt,
    render_runtime_prompt,
    word_budget_report,
)


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass

    text = render_runtime_prompt()
    print("=== 运行时提示词（前 700 字符）===")
    print(text[:700])
    if len(text) > 700:
        print("…（略）")
    print()
    print(f"长度：{len(text)} 字符")
    print()

    budget = word_budget_report(text)
    print(f"词数：{budget['words']}（预算 {BUDGET_WORDS}，超出 {budget['over']}，"
          f"估算惩罚 -{budget['penalty']}）")
    print()

    audit = audit_runtime_prompt(text)
    print("=== 契约审计 ===")
    print(f"命中 {audit['contracts_present']}/{audit['contracts_total']} 条约定")
    print(f"verdict = {audit['verdict']}")
    if audit["missing"]:
        print(f"缺失 {len(audit['missing'])} 条：")
        for label in audit["missing"]:
            print(f"  ⚠️  {label}")
        print()
        print("缺失意味着实现里有这条行为，但提示词没告诉模型——")
        print("模型会靠猜，然后在边界上撞墙。")
    else:
        print("缺失 0 条 ✔")
    if audit["notes"]:
        print()
        print("备注：")
        for note in audit["notes"]:
            print(f"  - {note}")

    print()
    print(f"CONTRACTS 共 {len(CONTRACTS)} 条：")
    for key, (_pattern, label) in list(CONTRACTS.items())[:8]:
        print(f"  {key:<20} {label}")
    if len(CONTRACTS) > 8:
        print(f"  …（共 {len(CONTRACTS)} 条）")

    return 0 if not audit["missing"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
