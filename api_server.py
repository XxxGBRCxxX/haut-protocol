#!/usr/bin/env python3
"""
haut-protocol 的 REST 服务。

把 ``haut_protocol`` 包成 HTTP 接口，这样：
- 手机 App 能调（不用把协议重新实现一遍）
- QQ bot 能调（不用 import 这个包）
- 浏览器能直接试

**零依赖** —— 只用标准库 ``http.server``。装到哪儿都能跑，不用 pip install。

## 起

::

    python api_server.py --port 8000 --key 你的密钥

然后::

    curl -s http://127.0.0.1:8000/api/health

## 鉴权

除 ``/api/health`` 外，所有接口都要带 ``X-API-Key`` 头（或者 ``?key=``）。
密钥就是启动时 ``--key`` 传的那个；不传就用环境变量 ``HAUT_API_KEY``；
都没有就**随机生成一个并打在启动日志里**（不静默放行）。

## 接口

| 方法 | 路径 | 作用 |
| --- | --- | --- |
| GET | ``/api/health`` | 存活与版本，不要鉴权 |
| POST | ``/api/pangguai/send-code`` | 发验证码 |
| POST | ``/api/pangguai/login`` | 验证码登录，回 token |
| GET | ``/api/pangguai/shops`` | 附近店铺 |
| GET | ``/api/pangguai/devices`` | 某店铺的设备 |
| GET | ``/api/pangguai/latest`` | 最近用过的设备 |

POST 的 body 一律是 JSON。回包格式::

    {"ok": true,  "data": {...}}
    {"ok": false, "kind": "rejected|need_login|failed", "code": 2002,
     "message": "...", "raw": ...}
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from haut_protocol.core import Failed, NeedLogin, Ok, Rejected  # noqa: E402
from haut_protocol.platforms import pangguai  # noqa: E402

VERSION = "0.1.0"

#: 每个手机号的发码冷却（秒）。**与 App 上的倒计时同一个口径。**
SEND_CODE_COOLDOWN = 60

#: 冷却表：``{phone: 上次发码时刻}``。进程内，重启清空。
_last_send: dict[str, float] = {}
_last_send_lock = threading.Lock()

#: 运行时密钥。启动时确定。
API_KEY = ""


# ────────────────────────── 结果转换 ──────────────────────────

def to_payload(r) -> tuple[int, dict]:
    """把 ``Result`` 翻成 ``(HTTP 状态码, 回包 JSON)``。

    状态码的选法：
    - ``Ok`` → 200
    - ``NeedLogin`` → 401（客户端据此知道要去登录）
    - ``Rejected`` → 400（请求本身有问题，或服务器拒绝）
    - ``Failed`` → 502（上游/网络问题，不是客户端的错）
    """
    if isinstance(r, Ok):
        d = r.data
        if hasattr(d, "to_dict"):
            d = d.to_dict()
        return 200, {"ok": True, "data": d}
    if isinstance(r, NeedLogin):
        return 401, {"ok": False, "kind": "need_login", "message": r.hint}
    if isinstance(r, Rejected):
        return 400, {"ok": False, "kind": "rejected", "code": r.code,
                     "message": r.message, "raw": _safe(r.raw)}
    if isinstance(r, Failed):
        return 502, {"ok": False, "kind": "failed", "message": r.message}
    return 500, {"ok": False, "kind": "failed", "message": "未知的结果类型：" + type(r).__name__}


def _safe(v: Any) -> Any:
    """回包里的 ``raw`` 塞原样数据，但不能塞不可序列化的东西。"""
    try:
        json.dumps(v)
        return v
    except (TypeError, ValueError):
        return str(v)[:400]


# ────────────────────────── 请求处理 ──────────────────────────

class Handler(BaseHTTPRequestHandler):
    server_version = "haut-protocol/" + VERSION
    protocol_version = "HTTP/1.1"

    # ---- 路由表 ----
    def do_GET(self) -> None:
        self._dispatch("GET")

    def do_POST(self) -> None:
        self._dispatch("POST")

    def _dispatch(self, method: str) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        query = urllib.parse.parse_qs(parsed.query)

        # 健康检查不鉴权：部署时的存活探针不该需要密钥
        if path == "/api/health":
            self._json(200, {
                "ok": True, "data": {
                    "version": VERSION,
                    "platforms": ["pangguai"],
                    "time": int(time.time()),
                }
            })
            return

        if not self._authed(query):
            self._json(401, {"ok": False, "kind": "unauthorized",
                             "message": "缺 X-API-Key（或 ?key=），或者密钥不对"})
            return

        try:
            if method == "POST" and path == "/api/pangguai/send-code":
                return self._send_code()
            if method == "POST" and path == "/api/pangguai/login":
                return self._login()
            if method == "GET" and path == "/api/pangguai/shops":
                return self._shops(query)
            if method == "GET" and path == "/api/pangguai/devices":
                return self._devices(query)
            if method == "GET" and path == "/api/pangguai/latest":
                return self._latest(query)

            self._json(404, {"ok": False, "kind": "not_found",
                             "message": "没有这个接口：" + method + " " + path})
        except BrokenPipeError:
            pass
        except Exception as e:                       # noqa: BLE001 —— 兜底要回 JSON 不是栈
            self._json(500, {"ok": False, "kind": "failed",
                             "message": "服务内部出错：" + str(e)})

    # ---- 各接口 ----

    def _send_code(self) -> None:
        body = self._body()
        phone = str(body.get("phone") or "").strip()

        if len(phone) != 11 or not phone.isdigit():
            self._json(400, {"ok": False, "kind": "rejected",
                             "message": "手机号要 11 位数字"})
            return

        # 冷却：与 App 倒计时同一个口径。失败不记，免得网络抖一次用户白等一分钟
        now = time.time()
        with _last_send_lock:
            last = _last_send.get(phone, 0.0)
            wait = SEND_CODE_COOLDOWN - (now - last)
            if wait > 0:
                self._json(429, {
                    "ok": False, "kind": "cooldown",
                    "code": int(wait),
                    "message": "刚发过一条，还要等 " + str(int(wait)) + " 秒",
                })
                return

        r = pangguai.PangguaiClient().send_code(phone)
        if isinstance(r, Ok):
            with _last_send_lock:
                _last_send[phone] = now
        status, payload = to_payload(r)
        if isinstance(r, Ok):
            payload["data"] = {"phone": pangguai.mask(phone),
                               "cooldown": SEND_CODE_COOLDOWN}
        self._json(status, payload)

    def _login(self) -> None:
        body = self._body()
        phone = str(body.get("phone") or "").strip()
        code = str(body.get("code") or "").strip()
        status, payload = to_payload(pangguai.PangguaiClient().login_by_code(phone, code))
        self._json(status, payload)

    def _shops(self, query: dict) -> None:
        token = _first(query, "token") or self.headers.get("X-Token") or ""
        lat = _first(query, "lat") or ""
        lng = _first(query, "lng") or ""
        c = pangguai.PangguaiClient(token=token)
        status, payload = to_payload(c.nearby_shops(lat, lng))
        self._json(status, payload)

    def _devices(self, query: dict) -> None:
        token = _first(query, "token") or self.headers.get("X-Token") or ""
        shop_id = _first(query, "shopId") or ""
        c = pangguai.PangguaiClient(token=token)
        status, payload = to_payload(c.shop_points(shop_id))
        self._json(status, payload)

    def _latest(self, query: dict) -> None:
        token = _first(query, "token") or self.headers.get("X-Token") or ""
        category = _first(query, "category") or "001"
        c = pangguai.PangguaiClient(token=token)
        status, payload = to_payload(c.latest_used(category))
        self._json(status, payload)

    # ---- 工具 ----

    def _authed(self, query: dict) -> bool:
        got = self.headers.get("X-API-Key") or _first(query, "key") or ""
        # 定长比较，免得被按响应时间猜出来
        return secrets.compare_digest(got, API_KEY)

    def _body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0:
            return {}
        if n > 1_000_000:
            raise ValueError("body 太大了")
        raw = self.rfile.read(n)
        try:
            v = json.loads(raw.decode("utf-8", "replace"))
        except json.JSONDecodeError:
            return {}
        return v if isinstance(v, dict) else {}

    def _json(self, status: int, payload: dict) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt: str, *args) -> None:
        # 默认会把 IP 和时间打进 stderr；这里加个前缀好认
        sys.stderr.write("[api] " + (fmt % args) + "\n")


def _first(query: dict, name: str) -> Optional[str]:
    v = query.get(name)
    return v[0] if v else None


# ────────────────────────── 启动 ──────────────────────────

def main() -> int:
    global API_KEY

    ap = argparse.ArgumentParser(description="haut-protocol REST 服务")
    ap.add_argument("--host", default="127.0.0.1", help="监听地址，默认只听本机")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--key", default="", help="API 密钥；不给就读环境变量 HAUT_API_KEY")
    args = ap.parse_args()

    API_KEY = (args.key or os.environ.get("HAUT_API_KEY") or "").strip()
    generated = False
    if not API_KEY:
        # 不静默放行 —— 生成一个随机密钥并打出来，用户照抄进客户端
        API_KEY = "hk_" + secrets.token_hex(16)
        generated = True

    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    srv.daemon_threads = True

    print("=" * 56)
    print("haut-protocol " + VERSION)
    print("监听 http://" + args.host + ":" + str(args.port))
    print("API Key: " + API_KEY + ("   ← 随机生成的，请记下" if generated else ""))
    print("=" * 56)
    print("试试：")
    print("  curl -s http://" + args.host + ":" + str(args.port) + "/api/health")
    print("  curl -s -H 'X-API-Key: " + API_KEY + "' \\")
    print("       -X POST http://" + args.host + ":" + str(args.port) +
          "/api/pangguai/send-code \\")
    print("       -H 'Content-Type: application/json' -d '{\"phone\":\"13800138000\"}'")
    print()

    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n收到 Ctrl-C，停了。")
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
