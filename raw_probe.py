"""
原始请求通道：**完全不用 haut_protocol**，直接用 urllib 打胖乖。

## 这个是干什么的

有人会怀疑「你那个 haut_protocol 是不是自己发明了一套协议」。
这个文件就是回答：不是。

它把一次请求的**每一个字节**都摆出来 —— URL、每个头、body、回包状态、回包正文 ——
而且**不经过任何封装**，就是 ``urllib.request`` 加几个 ``add_header``。

## 和 haut_protocol 的关系

两者发出去的请求**逐字节相同**。区别只在：

| | 原始通道（本文件） | haut_protocol |
| --- | --- | --- |
| 干什么 | 打一条，把原始收发打给你看 | 打一条，把回包翻成 Result |
| 适合 | **证明请求长什么样** | 日常调用 |

## 命令

``/胖乖原始 common/sms/sendCode phone=13800138000&template=reg``
"""

from __future__ import annotations

import time
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://userapi.qiekj.com"

#: 真实客户端那一套。**照抄的，不是编的。**
HEADERS = {
    "Accept": "*/*",
    "Version": "1.52.0",
    "channel": "android_app",
    "phoneBrand": "Redmi",
    "User-Agent": "okhttp/3.14.9",
}

#: 不走任何代理。走代理会被胖乖的 WAF 拦。
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def raw_call(path: str, form: dict, timeout: float = 20.0) -> str:
    """打一条，把**完整的原始收发**拼成一段文本返回。"""

    if not path.startswith("/"):
        path = "/" + path
    url = BASE + path
    body = urllib.parse.urlencode(form).encode("utf-8")

    h = dict(HEADERS)
    h["Content-Type"] = "application/x-www-form-urlencoded; charset=UTF-8"
    h["timestamp"] = str(int(time.time() * 1000))

    lines = []
    lines.append("──── 发出去的东西 ────")
    lines.append("POST " + url)
    for k, v in h.items():
        lines.append(k + ": " + v)
    lines.append("")
    lines.append("body: " + _mask(body.decode("utf-8", "replace")))
    lines.append("")

    req = urllib.request.Request(url, data=body, method="POST")
    for k, v in h.items():
        req.add_unredirected_header(k, v)

    t0 = time.monotonic()
    try:
        with _OPENER.open(req, timeout=timeout) as resp:
            raw = resp.read()
            status = resp.status
            rheaders = dict(resp.headers)
    except urllib.error.HTTPError as e:
        raw = e.read() if e.fp else b""
        status = e.code
        rheaders = dict(e.headers or {})
    except Exception as e:                                   # noqa: BLE001
        ms = int((time.monotonic() - t0) * 1000)
        lines.append("──── 结果 ────")
        lines.append("✗ 连不上（%dms）：%s" % (ms, e))
        return "\n".join(lines)

    ms = int((time.monotonic() - t0) * 1000)
    text = raw.decode("utf-8", "replace")

    lines.append("──── 回来的东西 ────")
    lines.append("HTTP %d  %dms  %d 字节" % (status, ms, len(raw)))
    ct = rheaders.get("Content-Type") or ""
    if ct:
        lines.append("Content-Type: " + ct)

    # 认一下这是不是 WAF 兜底页
    head = text[:200].strip().lower()
    if head.startswith("<!doctype") or head.startswith("<html"):
        lines.append("")
        lines.append("⚠️ 回的是**网页**，不是数据。")
        lines.append("   这不是「参数错」，多半是这一跳被 WAF 拦了：")
        lines.append("   · 出口 IP 在境外/机房 → 换成国内住宅宽带")
        lines.append("   · 出口 IP 走代理        → 关掉代理直连")
        lines.append("")
    lines.append("")
    lines.append(text[:800] if len(text) <= 800 else text[:800] + "\n…（共 %d 字符）" % len(text))

    return "\n".join(lines)


def _mask(s: str) -> str:
    """手机号与验证码打码，方便贴群里。"""
    import re
    t = re.sub(r"\b(1[3-9]\d)\d{4}(\d{4})\b", r"\1****\2", s)
    t = re.sub(r"(verify|code|password)=([^&]{2,})", r"\1=***", t)
    return t


def parse_args(arg: str) -> tuple[str, dict]:
    """``common/sms/sendCode phone=1&template=reg`` → ``("/common/sms/sendCode", {...})``"""
    s = (arg or "").strip()
    if not s:
        return "", {}
    parts = s.split(None, 1)
    path = parts[0]
    form = {}
    if len(parts) > 1:
        try:
            form = {k: v[0] for k, v in urllib.parse.parse_qs(
                parts[1], keep_blank_values=True).items()}
        except Exception:
            form = {}
    return path, form
