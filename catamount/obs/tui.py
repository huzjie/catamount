# -*- coding: utf-8 -*-

"""极简 TUI：不依赖 curses，只按帧重绘。

`catamount tui` 给一个"盯着看"的窗口：根目录、工具数、最近 8 条 trace。
在 SSH 里也好看得清，因为它只用 ANSI 清屏 + 等宽表格。
"""
from __future__ import annotations

import sys
import time

CLEAR = "\x1b[2J\x1b[H"
BOLD = "\x1b[1m"
DIM = "\x1b[2m"
RESET = "\x1b[0m"


def render_frame(mount, *, width: int = 78) -> str:
    lines = []
    s = mount.summary()
    title = f"catamount \u2014 {s['catalog']['servers']} server(s), {s['inodes']} inodes"
    lines.append(BOLD + title + RESET)
    lines.append("=" * width)
    lines.append(f"root entries: {', '.join(mount.ls('')) or '(empty)'}")
    lines.append(f"tools {s['catalog']['tools']}  resources {s['catalog']['resources']}  "
                 f"skills {s['catalog']['skills']}  templates {s['catalog']['templates']}")
    lines.append(f"vfs ops: " + "  ".join(f"{k}={v}" for k, v in s["stats"]["counts"].items() if v))
    lines.append("-" * width)
    lines.append(BOLD + "recent tool calls" + RESET)
    calls = mount.executor.last(8) if mount.executor else []
    if not calls:
        lines.append(DIM + "  (none yet \u2014 run a tool)" + RESET)
    for call in calls:
        lines.append(f"  {call['id']:<10} {call['server']}/{call['tool']:<22} "
                     f"{call['status']:<8} {call['elapsed_ms']:>8.2f} ms")
    lines.append("-" * width)
    lines.append(DIM + "q = quit   r = refresh" + RESET)
    return "\n".join(lines)


def loop(mount, *, interval: float = 1.0, max_frames: int = 0) -> int:
    frames = 0
    try:
        while True:
            sys.stdout.write(CLEAR + render_frame(mount))
            sys.stdout.flush()
            frames += 1
            if max_frames and frames >= max_frames:
                return 0
            time.sleep(interval)
    except KeyboardInterrupt:
        return 0


__all__ = ["render_frame", "loop"]
