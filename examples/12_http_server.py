# -*- coding: utf-8 -*-
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

"""HTTP 控制面：起服务、打几个端点、退出。

    python examples/12_http_server.py

`serve(config, host, port, once)` 自己负责建挂载点。起在守护线程里，
主线程打完请求就退。
"""
import json
import sys
import threading
import time
import urllib.request

from catamount.obs.http import serve

PORT = 8799
CONFIG = {
    "mount": {"root": "./mnt", "named": False, "readonly": True},
    "servers": [{"name": "docs", "transport": "memory", "fixture": "docs"}],
}


def get(path: str) -> tuple[int, object]:
    url = f"http://127.0.0.1:{PORT}{path}"
    try:
        with urllib.request.urlopen(url, timeout=5) as resp:
            raw = resp.read().decode("utf-8")
            try:
                return resp.status, json.loads(raw)
            except json.JSONDecodeError:
                return resp.status, raw
    except Exception as exc:  # noqa: BLE001
        return 0, f"{type(exc).__name__}: {exc}"


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass

    th = threading.Thread(
        target=serve,
        kwargs={"config": CONFIG, "host": "127.0.0.1", "port": PORT, "once": False},
        daemon=True,
    )
    th.start()

    # 等端口起来，最多 5 秒。起不来就是真有问题，不无限等。
    ready = False
    for _ in range(50):
        status, _body = get("/health")
        if status == 200:
            ready = True
            break
        time.sleep(0.1)
    if not ready:
        print(f"服务没起来（端口 {PORT}）")
        return 1

    for path in ("/health", "/v1/spec", "/v1/search?q=page", "/metrics"):
        status, body = get(path)
        shown = body if isinstance(body, str) else json.dumps(body, ensure_ascii=False)
        if len(shown) > 200:
            shown = shown[:197] + "..."
        print(f"{path:<22} {status}  {shown}")

    print()
    print("（服务在守护线程，主线程退出即结束）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
