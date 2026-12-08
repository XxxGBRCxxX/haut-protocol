#!/usr/bin/env python3
"""
胖乖请求转发服务。**跑在国内的机器上**，给香港那台 bot 用。

## 解决什么问题

``userapi.qiekj.com`` 是国内服务。香港机房 IP 访问它会被 WAF 直接拦成一个 HTML 兜底页 ——
协议、签名、UA 全对也没用，这是 IP 归属地的事。

实测对照：

| 来源 | 结果 |
| --- | --- |
| 国内家用宽带 | ``{"code":0,"msg":"成功"}`` |
| 香港机房 | 一整个 HTML 兜底页 |

所以让香港那台把请求发给这里，由这里（国内 IP）去打胖乖，再把回包原样带回去。

## 起（在国内的电脑/服务器上）

::

    python relay_server.py --port 8900 --key 你的密钥

## 香港那台怎么用

把 bot 里的 ``BASE`` 指到这台机器::

    https://userapi.qiekj.com  →  http://<国内IP>:8900/relay

或者更省事：在插件的 `_conf_schema.json` 里填 `pangguai_relay_base`。

## 安全

- 必须有密钥（``--key`` 或环境变量 ``HAUT_RELAY_KEY``），不然对公网开放等于替别人刷接口
- **只允许转发到白名单里的 host**（默认只有 ``userapi.qiekj.com``），防止被当成通用代理
- 只支持 POST 表单（胖乖就这一种），不支持任意 URL

## 不带负载

这一层**不解析、不改写**回包 —— 原样透传状态码、Content-Type、body。
这样胖乖改版时这里不用跟着改。
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Optional

VERSION = "0.1.0"

#: 允许转发的目标。**只有这些 host 能被转发** —— 不做通用代理。
ALLOWED_HOSTS = {"userapi.qiekj.com"}

#: 运行时密钥。
RELAY_KEY = ""

#: 转发出去时用的 opener。**不走任何代理** —— 走代理就白费了国内 IP 的优势。
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))

#: 单次转发超时（秒）。
UPSTREAM_TIMEOUT = 25.0


class Handler(BaseHTTPRequestHandler):
    server_version = "pg-relay/" + VERSION
    protocol_version = "HTTP/1.1"

    # ---- 路由 ----

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path.rstrip("/") == "/health":
            self._json(200, {
                "ok": True,
                "data": {"version": VERSION, "allowed": sorted(ALLOWED_HOSTS)},
            })
            return
        self._json(404, {"ok": False, "message": "只有 /relay 和 /health"})

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.rstrip("/")
        if path != "/relay":
            self._json(404, {"ok": False, "message": "只有 /relay 和 /health"})
            return

        if not self._authed(parsed):
            self._json(401, {"ok": False, "message": "缺 X-Relay-Key，或者密钥不对"})
            return

        # 目标地址与表单都从请求头/body 里拿
        target = (self.headers.get("X-Target-Url") or "").strip()
        if not target:
            self._json(400, {"ok": False, "message": "缺 X-Target-Url 头"})
            return

        host = urllib.parse.urlparse(target).hostname or ""
        if host not in ALLOWED_HOSTS:
            self._json(403, {
                "ok": False,
                "message": "这个 host 不在白名单里：" + host +
                           "。允许的是：" + "、".join(sorted(ALLOWED_HOSTS)),
            })
            return

        n = int(self.headers.get("Content-Length") or 0)
        if n > 500_000:
            self._json(413, {"ok": False, "message": "body 太大了"})
            return
        body = self.rfile.read(n) if n > 0 else b""

        # **用 haut_protocol 的 HttpClient 发**，不自己搓 urllib。
        #
        # 那一层已经在真服务器上验过能回 `{"code":0,"msg":"成功"}`，
        # 而手工构造的 Request 怎么调都回 405 —— 差别在 urllib 默认会塞什么头，
        # 与其一个个排除，不如直接复用验过的那条路。
        have = {k.lower(): v for k, v in self.headers.items()}
        hdrs = {
            # **不要设 Host** —— 显式设了会让 WAF 回 405，让 urllib 自己加
            "Accept": "*/*",
            "Version": have.get("version", "1.52.0"),
            "channel": have.get("channel", "android_app"),
            "phoneBrand": have.get("phonebrand", "Redmi"),
            "User-Agent": have.get("user-agent", "okhttp/3.14.9"),
            "timestamp": have.get("timestamp") or str(int(__import__("time").time() * 1000)),
        }
        tok = have.get("authorization") or have.get("x-token") or ""
        if tok:
            hdrs["Authorization"] = tok

        # 表单解析出来再交给 post_form，让那一层自己 urlencode
        form = {}
        try:
            parsed_body = urllib.parse.parse_qs(body.decode("utf-8", "replace"),
                                                keep_blank_values=True)
            form = {k: v[0] for k, v in parsed_body.items()}
        except Exception:
            form = {}

        sys.stderr.write("[relay] -> " + target + " headers=" + str(sorted(hdrs.keys())) + "\n")

        from haut_protocol.core import HttpClient
        try:
            resp = HttpClient(timeout=UPSTREAM_TIMEOUT).post_form(target, form, hdrs)
            status = resp.status
            raw = resp.body.encode("utf-8")
            ctype = "application/json; charset=utf-8"
        except Exception as e:                                   # noqa: BLE001
            self._json(502, {"ok": False, "message": "转发失败：" + str(e)})
            return
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("X-Relay-From", "pg-relay/" + VERSION)
        self.end_headers()
        self.wfile.write(raw)

    # ---- 工具 ----

    def _authed(self, parsed) -> bool:
        got = self.headers.get("X-Relay-Key") or ""
        if not got:
            q = urllib.parse.parse_qs(parsed.query)
            got = (q.get("key") or [""])[0]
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

    ap = argparse.ArgumentParser(description="胖乖请求转发（跑在国内机器上）")
    ap.add_argument("--host", default="0.0.0.0", help="监听地址，默认所有网卡")
    ap.add_argument("--port", type=int, default=8900)
    ap.add_argument("--key", default="", help="密钥；不给就读 HAUT_RELAY_KEY")
    args = ap.parse_args()

    RELAY_KEY = (args.key or os.environ.get("HAUT_RELAY_KEY") or "").strip()
    generated = False
    if not RELAY_KEY:
        RELAY_KEY = "rk_" + secrets.token_hex(16)
        generated = True

    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    srv.daemon_threads = True

    print("=" * 60)
    print("pg-relay " + VERSION + "  —— 跑在国内机器上，给境外 bot 用")
    print("监听 http://" + args.host + ":" + str(args.port))
    print("密钥: " + RELAY_KEY + ("   ← 随机生成的，请记下" if generated else ""))
    print("允许转发到: " + "、".join(sorted(ALLOWED_HOSTS)))
    print("=" * 60)
    print("香港那台这样调：")
    print("  POST http://<这台机器的IP>:" + str(args.port) + "/relay")
    print("  X-Relay-Key: " + RELAY_KEY)
    print("  X-Target-Url: https://userapi.qiekj.com/common/sms/sendCode")
    print("  Content-Type: application/x-www-form-urlencoded")
    print("  body: phone=13800138000&template=reg")
    print()
    print("自测：")
    print("  curl -s http://127.0.0.1:" + str(args.port) + "/health")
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
