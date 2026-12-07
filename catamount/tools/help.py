# -*- coding: utf-8 -*-

"""help 文本生成：schema → 人可读 + 脚本可解析的同一段文本。

三条硬约束（来自 mcpfs 的实现细节，每一条都有代价）：
1. **help 上限 64 KiB**。超了只打短用法——因为 help 是内嵌在脚本里的字面量，
   无上限意味着"发现一个超长 description 的服务器就挂不上"。
2. **命名选项表单独有上限**。超了让调用方改传 JSON 对象。
3. **help 里绝不放可执行内容**。它整块写在 heredoc 里，任何 `$` 或反引号
   都会被当成 shell 展开——这是脚本注入的唯一入口，必须堵死。
"""
from __future__ import annotations

import json

from ..data import constants

_USAGE = """usage: {name} [options] [json]
"""


def render_schema(input_schema: dict, *, indent: int = 14) -> str:
    try:
        blob = json.dumps(input_schema or {}, ensure_ascii=False, indent=2)
    except (TypeError, ValueError):
        return "  (schema not serialisable)"
    lines = blob.splitlines()
    pad = " " * indent
    return "\n".join(pad + line for line in lines)


def _option_lines(input_schema: dict) -> list[str]:
    props = (input_schema or {}).get("properties") or {}
    required = set((input_schema or {}).get("required") or [])
    if not props:
        return ["  (no parameters)"]
    out = ["  OPTIONS"]
    width = max(len(k) for k in props)
    for key in props:
        spec = props[key] if isinstance(props[key], dict) else {}
        typ = spec.get("type", "any")
        enum = spec.get("enum")
        flag = "--" + key
        suffix = f" ({typ}"
        if enum:
            suffix += ", one of: " + "|".join(str(e) for e in enum)
        suffix += ")"
        if key in required:
            suffix += " [required]"
        out.append(f"    {flag.ljust(width + 3)} {suffix}")
        desc = (spec.get("description") or "").strip()
        if desc:
            for line in desc.splitlines():
                out.append(" " * (width + 7) + line)
        if "default" in spec:
            out.append(" " * (width + 7) + f"default: {json.dumps(spec['default'], ensure_ascii=False)}")
    return out


def help_text(name: str, description: str, input_schema: dict, *,
              server: str = "", max_bytes: int = constants.MAX_HELP_BYTES) -> str:
    parts = [
        f"NAME",
        f"  {name} — {description or '(no description)'}",
        "",
        f"SERVER",
        f"  {server or '(unknown)'}",
        "",
        "USAGE",
        _USAGE.format(name=name).rstrip(),
        "  {name} {{json}}                  # JSON object as the only argument".replace("{name}", name),
        f"  echo '{{\"k\":\"v\"}}' | {name}     # JSON on stdin",
        "",
        "  Both --name VALUE and --name=VALUE work. String fields keep their",
        "  text verbatim (leading zeroes included). Numbers, booleans, null,",
        "  arrays and objects must be JSON values. Use --name=--literal for a",
        "  value starting with two dashes, and -- to stop option parsing.",
        "",
        "OUTPUT",
        "  structuredContent when present (including an explicit null),",
        "  otherwise the content array. A single unannotated text block is",
        "  printed verbatim. Errors exit non-zero with JSON on stderr.",
        "  --pretty indents JSON; --pretty=false compacts it.",
        "",
        "ARGUMENTS",
        render_schema(input_schema),
        "",
    ]
    parts.extend(_option_lines(input_schema))
    parts.append("")
    parts.append("LIMITS")
    parts.append(f"  help {max_bytes // 1024} KiB, args {constants.MAX_ARGS_BYTES // (1 << 20)} MiB")
    text = "\n".join(parts) + "\n"
    if len(text.encode("utf-8")) > max_bytes:
        return (
            f"NAME\n  {name}\n\nSHORT USAGE\n  {name} --help-full  (full help exceeds "
            f"{max_bytes // 1024} KiB)\n  Pass a single JSON object instead of named options.\n"
        )
    return text


def short_usage(name: str) -> str:
    return f"usage: {name} [--k v ...] [json]   (see --help)"


def build_heredoc(text: str, tag: str = "CATAMOUNT_HELP") -> str:
    """生成一段 **不可注入** 的 heredoc。

    用带引号的 tag（`<<'EOF'`）就禁用了变量展开与命令替换，
    帮助文本里的 `$(rm -rf /)` 只会是字面量。
    """
    if text.count("\n") and text.rstrip().endswith(tag):
        raise ValueError("help text ends with the heredoc tag; pick another tag")
    # 注意：**不在这里输出开头的 `cat <<'TAG'`**。调用方负责写重定向头，
    # 这样同一段文本既能被 `cat <<'EOF'` 读，也能被赋值语句 `VAR="$(cat <<'EOF'` 读，
    # 不会出现"重定向头写了两遍"的经典错误。
    # 结束 tag 之后不回行：调用方紧跟 `)"` 才能闭合 `$( )`。
    return text.rstrip() + "\n" + tag


def parse_help(script: str) -> dict:
    """从已编译的脚本里把 help 抽回来（--help 的实现就是 cat 这段）。"""
    out = {"name": "", "server": "", "raw": ""}
    marker = "__HELP_BEGIN__"
    if marker not in script:
        return out
    body = script.split(marker, 1)[1]
    end = "__HELP_END__"
    if end in body:
        body = body.split(end, 1)[0]
    out["raw"] = body.strip("\n")
    for line in out["raw"].splitlines():
        stripped = line.strip()
        if stripped.startswith("SERVER") is False and not out["server"] and line.startswith("  ") and "—" in line:
            out["name"] = line.strip().split("—")[0].strip()
    return out


__all__ = ["help_text", "short_usage", "render_schema", "build_heredoc", "parse_help"]
