# -*- coding: utf-8 -*-

"""工具层：把 MCP 工具编译成**可执行的 Bash 脚本**。

为什么是 Bash 而不是 Python？
因为"executable"在 POSIX 里的含义是"能 execve"。把工具做成普通脚本文件，
`ls -l` 一眼看出可执行位、`./tools/x --help` 就能看 schema、
模型/用户/CI 都用同一套方式调用——不需要为"调用工具"发明第五种协议。
"""
from .argv import coerce_typed, decode_args, encode_args, parse_argv
from .compiler import compile_script, script_shebang
from .help import help_text, render_schema
from .jobs import JobTable, background_stream

__all__ = [
    "coerce_typed",
    "decode_args",
    "encode_args",
    "parse_argv",
    "compile_script",
    "script_shebang",
    "help_text",
    "render_schema",
    "JobTable",
    "background_stream",
]
