#!/usr/bin/env python3
"""
胖乖请求转发服务（v2）。**跑在国内机器上**，给香港/境外那台 bot 用。

## 为什么要它

`userapi.qiekj.com` 是国内服务。境外机房 IP 打过去，不管头对不对，
都回 **HTTP 405 + 阿里云 WAF 页**：

```
#1 POST userapi.qiekj.com/common/sms/sendCode  405  153ms
   → Accept=*/* Version=1.52.0 channel=android_app User-Agent=okhttp/3.14.9
   → body: phone=150****5824&template=reg
   ← <!doctypehtml>...<title>405</title>
```

同一份代码在国内宽带上回 `{"code":0,"msg":"成功"}`。**这是 IP 归属地的事。**

## v2 改了什么

v1 自己用 `urllib` 拼请求，怎么调都回 405 —— 而**同一台机器上用
`haut_protocol.PangguaiClient` 直连却能通**。

所以 v2 干脆不自己拼了：**转发层直接用 `PangguaiClient`**。
那一层已经在真服务器上证过能回 `code: 0`。

## 起（在国内的电脑/服务器上）

::

    python relay_v2.py --port 8900 --key 你的密钥

如果这台机器有公网 IP，境外那台就能直接连；
没有的话用内网穿透（frp / cloudflared）把它露出去。

## 香港那台怎么接

在 `main.py` 里把 `_PG_BASE` 指到这台：

```python
_PG_BASE = "http://<国内IP>:8900/proxy"
```

转发层认 `POST /proxy/<原路径>`，body 原样是表单。
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from haut_protocol.core import Failed, NeedLogin, Ok, Rejected   # noqa: E402
from haut_protocol.platforms import pangguai                     # noqa: E402

VERSION = "0.2.0"
RELAY_KEY = ""


class Handler(BaseHTTPRequestHandler):
    server_version = "pg-relay/" + VERSION
    protocol_version = "HTTP/1.1"

    def do_GET(self) -> None:
        p = urllib.parse.urlparse(self.path).path.rstrip("/")
        if p == "/health":
            self._json(200, {"ok": True, "data": {"version": VERSION,
                                                  "ua": pangguai.USER_AGENT}})
            return
        self._json(404, {"ok": False, "message": "只有 /proxy/... 和 /health"})

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if not path.startswith("/proxy/"):
            self._json(404, {"ok": False, "message": "只有 /proxy/... 和 /health"})
            return

        if not self._authed(parsed):
            self._json(401, {"ok": False, "message": "缺 X-Relay-Key，或者密钥不对"})
            return

        # /proxy/common/sms/sendCode  →  /common/sms/sendCode
        target_path = "/" + path[len("/proxy/"):]

        n = int(self.headers.get("Content-Length") or 0)
        if n > 500_000:
            self._json(413, {"ok": False, "message": "body 太大了"})
            return
        raw = self.rfile.read(n) if n > 0 else b""

        # 表单原样解析
        form = {}
        try:
            q = urllib.parse.parse_qs(raw.decode("utf-8", "replace"), keep_blank_values=True)
            form = {k: v[0] for k, v in q.items()}
        except Exception:
            form = {}

        token = self.headers.get("X-Pg-Token") or ""
        sys.stderr.write("[relay] -> %s  form=%s\n" % (target_path, list(form.keys())))

        # **核心：用 PangguaiClient 发，不自己拼 urllib。**
        # 那一层在真服务器上证过能回 {"code":0}。
        try:
            c = pangguai.PangguaiClient(token=token)
            r = c.call(target_path, form)
        except Exception as e:                                   # noqa: BLE001
            self._json(502, {"ok": False, "message": "转发失败：" + str(e)})
            return

        # 把 Result 原样翻回 JSON 给调用方 —— 保持与上游一致的语义
        if isinstance(r, Ok):
            self._json(200, {"code": 0, "msg": "ok", "data": r.data})
        elif isinstance(r, NeedLogin):
            self._json(200, {"code": 2, "msg": r.hint, "data": None})
        elif isinstance(r, Rejected):
            self._json(200, {"code": r.code, "msg": r.message, "data": r.raw})
        elif isinstance(r, Failed):
            self._json(502, {"ok": False, "message": r.message})
        else:
            self._json(500, {"ok": False, "message": "未知结果"})

    def _authed(self, parsed) -> bool:
        got = self.headers.get("X-Relay-Key") or ""
        if not got:
            got = (urllib.parse.parse_qs(parsed.query).get("key") or [""])[0]
        return secrets.compare_digest(got, RELAY_KEY)

    def _json(self, status: int, payload: dict) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt: str, *args) -> None:
        sys.stderr.write("[relay] " + (fmt % args) + "\n")


def main() -> int:
    global RELAY_KEY

    ap = argparse.ArgumentParser(description="胖乖转发 v2（跑在国内机器）")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8900)
    ap.add_argument("--key", default="")
    args = ap.parse_args()

    RELAY_KEY = (args.key or os.environ.get("HAUT_RELAY_KEY") or "").strip()
    gen = False
    if not RELAY_KEY:
        RELAY_KEY = "rk_" + secrets.token_hex(16)
        gen = True

    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    srv.daemon_threads = True

    print("=" * 62)
    print("pg-relay v%s  —— 跑在国内，给境外 bot 用" % VERSION)
    print("监听 http://%s:%d" % (args.host, args.port))
    print("密钥: " + RELAY_KEY + ("   ← 随机生成，请记下" if gen else ""))
    print("=" * 62)
    print("自测（在国内这台机器上跑）：")
    print('  curl -s http://127.0.0.1:%d/health' % args.port)
    print()
    print("境外那台把 _PG_BASE 改成：")
    print("  http://<这台的国内IP>:%d/proxy" % args.port)
    print("  并在请求头加 X-Relay-Key: " + RELAY_KEY)
    print()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n停了。")
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
