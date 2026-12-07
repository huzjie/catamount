# -*- coding: utf-8 -*-

"""命名空间：URI → POSIX 相对路径，以及反向查找。"""
from .codec import (
    decode_component,
    digest_name,
    encode_component,
    encode_uri,
    join,
    path_bytes,
    split_uri,
)
from .layout import (
    Namespace,
    build_paths,
    collision_prefix,
    root_entries,
    server_dir,
)

__all__ = [
    "decode_component",
    "digest_name",
    "encode_component",
    "encode_uri",
    "join",
    "path_bytes",
    "split_uri",
    "Namespace",
    "build_paths",
    "collision_prefix",
    "root_entries",
    "server_dir",
]
