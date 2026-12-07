# -*- coding: utf-8 -*-

"""运行时提示词：只写五个契约 + 一个审计器。

五个契约（缺一个就打回 draft）：

  1. 工具是什么      —— 只有 bash / 一个 helper
  2. 超时归谁        —— 模型自己设，默认 120 秒
  3. 历史在哪        —— transcript.json，模型可编辑
  4. 花了多少钱      —— 每轮一行计量
  5. 什么时候算完     —— 明确完成判据

为什么要审计？因为提示词从 200 词膨胀到 900 词，通常只需要一个月的
「再加一条小规则」。人眼看不出来，脚本一眼能拦住。
"""
from __future__ import annotations

import re

CONTRACTS = {
    "tools": (r"\b(bash|helper|script)\b", "工具是什么"),
    "timeout": (r"\b(timeout|default\s+120)\b", "超时归谁"),
    "memory": (r"\b(transcript|memory|history)\b", "历史在哪"),
    "meter": (r"\b(meter|cost|tokens?)\b", "花了多少钱"),
    "done": (r"\b(done|finish|exit\s+0|complete)\b", "什么时候算完"),
}

BUDGET_WORDS = 300

_TEMPLATE = """You are operating inside catamount, a read-only filesystem view of
one or more MCP servers. Your loop is:

1. Run `bash <command> [timeout_s]`. The only tool is bash. A shell
   one-liner, a script you write yourself, or a call to
   `mnt/tools/<name>` are all just bash.
2. After each turn the harness appends one meter line:
   `[harness] turn N | ctx T tokens | in I (cached C) | out O | $D | M min`
3. Your conversation lives in `transcript.json` in native API message
   format. You may rewrite that file with a script to prune logs or
   compress history. Nothing else truncates it.

Timeouts are yours: pass `timeout_s` yourself, default 120, range 1 to
86400. Long jobs may run in the background; poll them with bash.

You are done when the task's own acceptance check passes and you can
show the command output that proves it. Then exit 0.
"""


def render_runtime_prompt() -> str:
    return _TEMPLATE


def audit_runtime_prompt(text: str) -> dict:
    words = len(re.findall(r"\S+", text))
    chars = len(text)
    present = []
    missing = []
    for key, (pattern, label) in CONTRACTS.items():
        if re.search(pattern, text, re.IGNORECASE):
            present.append(key)
        else:
            missing.append(label)
    notes = []
    if words > BUDGET_WORDS:
        notes.append(f"提示词 {words} 词，超预算 {BUDGET_WORDS}；"
                     f"每 100 词约 -0.015 能力（本项目假说表）")
    if missing:
        notes.append("缺少契约: " + "、".join(missing))
    if re.search(r"^\s*\d+\.\s*\w+ing\b", text, re.MULTILINE):
        pass  # 编号步骤本身不是问题，只有"规定工作流"才是
    if "always" in text.lower() or "never" in text.lower():
        notes.append("出现 always/never 这类硬规则；它们会在具体报错前把模型锁死")
    verdict = "runtime" if not missing and words <= BUDGET_WORDS * 2 else "draft"
    return {
        "words": words,
        "chars": chars,
        "budget_words": BUDGET_WORDS,
        "contracts_present": len(present),
        "contracts_total": len(CONTRACTS),
        "missing": missing,
        "notes": notes,
        "verdict": verdict,
    }


def word_budget_report(text: str) -> dict:
    words = len(re.findall(r"\S+", text))
    over = max(0, words - BUDGET_WORDS)
    return {"words": words, "over": over, "penalty": round(over / 100 * 0.015, 4)}


__all__ = ["render_runtime_prompt", "audit_runtime_prompt", "word_budget_report",
           "CONTRACTS", "BUDGET_WORDS"]
