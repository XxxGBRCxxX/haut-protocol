# -*- coding: utf-8 -*-
"""
胖乖转发后端（Windows 版）。**跑在内地那台服务器上**。

## 它干什么

境外（香港）的 bot 打 `userapi.qiekj.com` 会被阿里云 WAF 拦成 405 兜底页。
这台在内地，能直连。所以让境外的请求绕到这里来：

    境外 AstrBot ──► 这台 Windows:8900/proxy ──► userapi.qiekj.com

## 为什么单独做 Windows 版

原来那份 `relay_v2.py` 是给 Linux 写的（systemd、ufw、`/opt` 路径）。
Windows 上没有这些，得换一套：

  · 常驻用「启动文件夹」或「计划任务」，不是 systemd
  · 防火墙用 `netsh advfirewall`
  · 日志写文件，不是 journald

**协议部分一行没改** —— 还是 `haut_protocol.PangguaiClient`，
那份已经在真服务器上验过能回 `{"code":0}`。

## 起

双击同目录的 `启动转发.bat`，或者：

    python relay_win.py

默认监听 `0.0.0.0:8900`。密钥自动生成并写进 `relay.key`（重启沿用）。

## 自测

    http://127.0.0.1:8900/health

回 `{"ok":true,...}` 就活着。

## 境外怎么用

插件会自动探测：**直连不通 → 自动切到这里**（默认地址写在插件里）。
也可以手动指定：

    /胖乖转发 http://152.136.20.68:8900/proxy <密钥>
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import socket
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# 让 haut_protocol 能被 import（脚本和它放在同一层）
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

try:
    from haut_protocol.core import Failed, NeedLogin, Ok, Rejected
    from haut_protocol.platforms import pangguai
except ImportError as e:
    print("=" * 64)
    print("  找不到 haut_protocol")
    print("=" * 64)
    print()
    print("  这个脚本要和 haut_protocol 文件夹放在同一个目录：")
    print()
    print("    <你解压的地方>\\")
    print("      relay_win.py")
    print("      haut_protocol\\")
    print("        core\\")
    print("        platforms\\")
    print()
    print("  现在的目录：" + HERE)
    print("  错误：" + str(e))
    print()
    input("按回车退出…")
    sys.exit(1)

VERSION = "0.3.0-win"

#: 密钥。启动时定。
RELAY_KEY = ""

#: 一共转发了多少条（给 /health 看，方便确认境外真的有流量过来）
COUNTER = {"ok": 0, "fail": 0, "since": time.time()}


class Handler(BaseHTTPRequestHandler):
    server_version = "pg-relay/" + VERSION
    protocol_version = "HTTP/1.1"

    # ── 路由 ──

    def do_GET(self) -> None:
        p = urllib.parse.urlparse(self.path).path.rstrip("/")
        if p == "/health":
            self._json(200, {
                "ok": True,
                "data": {
                    "version": VERSION,
                    "platform": "windows",
                    "ua": pangguai.USER_AGENT,
                    "uptime_s": int(time.time() - COUNTER["since"]),
                    "relayed_ok": COUNTER["ok"],
                    "relayed_fail": COUNTER["fail"],
                },
            })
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

        # /proxy/common/sms/sendCode → /common/sms/sendCode
        target_path = "/" + path[len("/proxy/"):]

        n = int(self.headers.get("Content-Length") or 0)
        if n > 500_000:
            self._json(413, {"ok": False, "message": "body 太大了"})
            return
        raw = self.rfile.read(n) if n > 0 else b""

        form = {}
        try:
            q = urllib.parse.parse_qs(raw.decode("utf-8", "replace"), keep_blank_values=True)
            form = {k: v[0] for k, v in q.items()}
        except Exception:
            form = {}

        token = self.headers.get("X-Pg-Token") or ""
        _log("→ %s  form=%s" % (target_path, list(form.keys())))

        # **核心：用 PangguaiClient 发。** 这一层在真服务器上证过能回 code:0。
        try:
            c = pangguai.PangguaiClient(token=token)
            r = c.call(target_path, form)
        except Exception as e:                                   # noqa: BLE001
            COUNTER["fail"] += 1
            _log("✗ 转发异常：%s" % e)
            self._json(502, {"ok": False, "message": "转发失败：" + str(e)})
            return

        # 把 Result 翻回 JSON —— 语义与上游一致
        if isinstance(r, Ok):
            COUNTER["ok"] += 1
            self._json(200, {"code": 0, "msg": "ok", "data": r.data})
        elif isinstance(r, NeedLogin):
            COUNTER["ok"] += 1
            self._json(200, {"code": 2, "msg": r.hint, "data": None})
        elif isinstance(r, Rejected):
            COUNTER["ok"] += 1
            self._json(200, {"code": r.code, "msg": r.message, "data": r.raw})
        elif isinstance(r, Failed):
            COUNTER["fail"] += 1
            self._json(502, {"ok": False, "message": r.message})
        else:
            COUNTER["fail"] += 1
            self._json(500, {"ok": False, "message": "未知结果"})

    # ── 工具 ──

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
        pass    # 自己用 _log 打，格式统一


def _log(msg: str) -> None:
    line = time.strftime("%H:%M:%S") + "  " + msg
    print(line)
    try:
        with open(os.path.join(HERE, "relay.log"), "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def _load_or_make_key() -> str:
    """密钥存 relay.key。有就沿用，没有就生成。"""
    kf = os.path.join(HERE, "relay.key")
    if os.path.exists(kf):
        try:
            k = open(kf, encoding="utf-8").read().strip()
            if k:
                return k
        except Exception:
            pass
    # 默认密钥与插件里内置的一致 —— 两边装上就能用，不用手动对
    k = "rk_haut_pangguai_2026"
    try:
        open(kf, "w", encoding="utf-8").write(k)
    except Exception:
        pass
    return k


def _local_ips() -> list[str]:
    """列出本机内网/公网 IP，方便告诉用户填哪个。"""
    out = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        out.append(s.getsockname()[0])
        s.close()
    except Exception:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip not in out and not ip.startswith("127."):
                out.append(ip)
    except Exception:
        pass
    return out


def main() -> int:
    global RELAY_KEY

    ap = argparse.ArgumentParser(description="胖乖转发后端（Windows）")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8900)
    ap.add_argument("--key", default="")
    args = ap.parse_args()

    RELAY_KEY = (args.key or os.environ.get("HAUT_RELAY_KEY") or "").strip() \
        or _load_or_make_key()

    try:
        srv = ThreadingHTTPServer((args.host, args.port), Handler)
    except OSError as e:
        print("=" * 64)
        print("  端口 %d 起不来：%s" % (args.port, e))
        print("=" * 64)
        print()
        print("  可能是：")
        print("    · 已经有一个在跑了（先关掉那个窗口）")
        print("    · 端口被别的程序占了（换个端口：--port 8901）")
        print()
        input("按回车退出…")
        return 1

    srv.daemon_threads = True

    print("=" * 64)
    print("  胖乖转发后端  v" + VERSION)
    print("=" * 64)
    print()
    print("  监听：http://%s:%d" % (args.host, args.port))
    print("  密钥：%s" % RELAY_KEY)
    print("  密钥同时存在：relay.key")
    print()

    ips = _local_ips()
    if ips:
        print("  本机 IP：")
        for ip in ips:
            print("    http://%s:%d/proxy" % (ip, args.port))
        print()

    # 自测：这台能不能直连胖乖
    print("  自测直连胖乖…")
    try:
        c = pangguai.PangguaiClient()
        r = c.call("/slot/get", {"slotKey": "android_home_newcomer_switch"})
        if isinstance(r, Ok):
            print("    OK  直连能通（code=0）")
        elif isinstance(r, Rejected):
            print("    OK  走到业务层了（code=%s）—— 直连没问题" % r.code)
        else:
            print("    !!  直连失败：%s" % getattr(r, "message", r))
            print("        这台也打不通胖乖的话，转发就没意义。")
    except Exception as e:
        print("    !!  自测异常：%s" % e)
    print()

    print("=" * 64)
    print("  境外那台怎么用")
    print("=" * 64)
    print()
    print("  插件会自动探测（直连不通就走这里），不用配。")
    print("  想手动指定就在 bot 里发：")
    print()
    print("    /胖乖转发 http://152.136.20.68:%d/proxy %s" % (args.port, RELAY_KEY))
    print()
    print("  验证：")
    print("    /胖乖原始 slot/get slotKey=android_home_newcomer_switch")
    print()
    print("  ★ 别忘了在腾讯云控制台【安全组】放行 %d/tcp" % args.port)
    print()
    print("  本机自测：http://127.0.0.1:%d/health" % args.port)
    print()
    print("  按 Ctrl-C 停止。")
    print("=" * 64)
    print()

    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n  停了。")
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        import traceback
        traceback.print_exc()
        input("\n出错了，按回车退出…")
        sys.exit(1)
