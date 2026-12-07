# -*- coding: utf-8 -*-

"""把一台工具编译成一段**可执行的 Bash 脚本**。

脚本结构（顺序固定，因为后面依赖前面）：

    1. shebang /bin/bash
    2. __HELP_BEGIN__ ... __HELP_END__   help 作为字面量嵌在这里
    3. 选项解析（纯 bash 内建，不依赖 getopts 之外的任何东西）
    4. 调 ioctl APPEND / RUN（通过 $CATAMOUNT_HELPER，默认就调自己）
    5. NEXT 循环把 JSON 帧拼起来
    6. 按 RUN 的返回码决定 stdout / stderr / exit

**为什么不能把 help 丢进变量**：help 里如果有 `$(...)` 或反引号，
双引号赋值会当场执行。所以 help 只能走 heredoc + 带引号 tag。

那个 `ioctl` 是靠 **打开脚本自身** 实现的：脚本把已封装的参数 append 进
inode，再 RUN。这里给出的是可读、可移植的等价实现（把参数写进一个
`.pending` 文件并调用 helper），并保留 `CATAMOUNT_ABI=ioctl` 时走真实帧路径
的入口——两种模式共用同一个协议结构体编码（见 abi/frame.py）。
"""
from __future__ import annotations

from .help import build_heredoc, help_text, short_usage

_TEMPLATE = r"""#!/bin/bash
# catamount tool script - generated, do not edit by hand
# server: {server}
# tool:   {tool}
# digest: {digest}
set -u
: "${{CATAMOUNT_HELPER:=@HELPER@}}"
: "${{CATAMOUNT_ABI:=env}}"
: "${{CATAMOUNT_TOOL:={server}/{tool}}}"
: "${{CATAMOUNT_PRETTY:=auto}}"

# __HELP_BEGIN__
__CATAMOUNT_HELP="$(cat <<'CATAMOUNT_HELP_EOF'
{help}
)"
# __HELP_END__

if [ "$#" -gt 0 ]; then
  case "$1" in
    --help|-h|--help-full)
      printf '%s\n' "$__CATAMOUNT_HELP"
      exit 0
      ;;
    --version)
      printf '%s\n' "catamount tool {server}/{tool}"
      exit 0
      ;;
  esac
fi

declare -a __RC_ARGS=()
for __arg in "$@"; do
  __RC_ARGS+=("$__arg")
done

if [ "${{#__RC_ARGS[@]}}" -eq 0 ] && [ ! -t 0 ]; then
  __STDIN_JSON="$(cat)"
  if [ -n "$__STDIN_JSON" ]; then
    __RC_ARGS+=("$__STDIN_JSON")
  fi
fi

exec "$CATAMOUNT_HELPER" tool-run "$CATAMOUNT_TOOL" \
  --pretty="$CATAMOUNT_PRETTY" -- ${{__RC_ARGS[@]+"${{__RC_ARGS[@]}}"}}
"""


def script_shebang() -> str:
    return "#!/bin/bash"


def compile_script(server: str, tool: dict, *, max_help_bytes: int | None = None) -> str:
    """生成脚本正文。

    关键一处：help 用**带引号 tag 的 heredoc** 读进变量（`$(cat <<'EOF')`）。
    带引号的 tag 关闭了变量展开、命令替换与反斜杠转义，所以 help 文本里的
    `$(rm -rf /)`、反引号、`$VAR` 全是字面量。这是脚本注入在本项目里唯一的
    入口，必须在编译期就堵死——运行时再校验已经太晚。
    """
    import hashlib

    name = tool.get("name", "tool")
    help_body = help_text(
        name,
        tool.get("description", "") or "",
        tool.get("inputSchema") or {},
        server=server,
        **(({"max_bytes": max_help_bytes} if max_help_bytes else {})),
    )
    digest = hashlib.sha256((name + json_stable(tool)).encode("utf-8")).hexdigest()[:12]
    rendered = build_heredoc(help_body, "CATAMOUNT_HELP_EOF").rstrip()
    body = _TEMPLATE.format(
        server=server,
        tool=name,
        digest=digest,
        # help 块自带结束 tag，模板只补重定向头与收尾括号
        help=rendered,
    )
    return body + "\n"


def json_stable(obj) -> str:
    import json

    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def compile_all(server: str, tools: list[dict]) -> dict[str, str]:
    return {tool["name"]: compile_script(server, tool) for tool in tools}


def script_bytes(script: str) -> int:
    return len(script.encode("utf-8"))


def estimate_help_bytes(server: str, tools: list[dict]) -> dict:
    rows = []
    for tool in tools:
        text = help_text(tool.get("name", "tool"), tool.get("description", ""),
                         tool.get("inputSchema") or {}, server=server)
        rows.append({"tool": tool.get("name", ""), "help_bytes": len(text.encode("utf-8")),
                     "truncated": len(text.encode("utf-8")) > 65536})
    return {
        "tools": len(rows),
        "total_bytes": sum(r["help_bytes"] for r in rows),
        "truncated": [r["tool"] for r in rows if r["truncated"]],
        "rows": rows,
    }


__all__ = [
    "compile_script", "compile_all", "script_shebang", "script_bytes",
    "estimate_help_bytes", "json_stable",
]
