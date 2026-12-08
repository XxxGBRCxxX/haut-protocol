"""
请求追踪：把每次出网的请求与回包记下来，出问题时能一条条看。

## 为什么要它

调胖乖那几轮，最难受的是「服务器回了网页」这句话 ——
**看不到到底发了什么**，只能靠猜。

有了这个模块，一个命令就能拿到：

```
#1 POST https://userapi.qiekj.com/common/sms/sendCode  200  12ms
   → headers: User-Agent=okhttp/3.14.9 Version=1.52.0 channel=android_app ...
   → body: phone=150****5824&template=reg
   ← {"code":2002,"msg":"今日获取验证码已达上限"}
```

## 三条安全约定

1. **token 一律打码**，只留前后各 4 位
2. **手机号打码**（138****8000）
3. 只留最近 [MAX] 条，不落盘 —— 进程重启就清空

## 怎么开

默认是开的（调试期）。生产环境想关就 ``trace.disable()``。
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Optional

#: 最多留多少条。太多了占内存，太少了不够看。
MAX = 40

#: 回包正文最多留多少字符。
BODY_KEEP = 400

#: 全局开关。
_enabled = True

_lock = threading.Lock()
_records: list["Record"] = []


@dataclass
class Record:
    """一次请求的完整记录。"""

    seq: int
    method: str
    url: str
    status: int
    ms: int
    req_headers: dict = field(default_factory=dict)
    req_body: str = ""
    resp_body: str = ""
    error: str = ""

    def render(self) -> str:
        """拼成一段人能读的东西。"""
        h = "  #%d %s %s  %s  %dms" % (
            self.seq, self.method, _short_url(self.url),
            self.status if self.status else "ERR", self.ms)

        bits = [h]

        if self.req_headers:
            # 只列关键的几个，全列太长
            keep = ("user-agent", "version", "channel", "phonebrand", "timestamp",
                    "accept", "content-type", "sign", "authorization", "cookie")
            shown = []
            for k, v in self.req_headers.items():
                if k.lower() in keep:
                    shown.append(k + "=" + _mask_secret(str(v)))
            if shown:
                bits.append("     → " + " ".join(shown))

        if self.req_body:
            bits.append("     → body: " + _mask_body(self.req_body))

        if self.error:
            bits.append("     ✗ " + self.error)
        elif self.resp_body:
            bits.append("     ← " + self.resp_body.replace("\n", " ")[:200])

        return "\n".join(bits)


def enable() -> None:
    global _enabled
    _enabled = True


def disable() -> None:
    global _enabled
    _enabled = False


def is_on() -> bool:
    return _enabled


def add(method: str, url: str, status: int, ms: int,
        req_headers: Optional[dict] = None,
        req_body: str = "",
        resp_body: str = "",
        error: str = "") -> None:
    """记一条。超过 [MAX] 就丢掉最老的。"""
    if not _enabled:
        return
    with _lock:
        seq = (_records[-1].seq + 1) if _records else 1
        _records.append(Record(
            seq=seq,
            method=method,
            url=url,
            status=status,
            ms=ms,
            req_headers=dict(req_headers or {}),
            req_body=req_body[:BODY_KEEP],
            resp_body=resp_body[:BODY_KEEP],
            error=error,
        ))
        while len(_records) > MAX:
            _records.pop(0)


def dump(last: int = 10) -> str:
    """把最近几条拼成一段文本。没有记录时如实说。"""
    with _lock:
        rs = list(_records)[-last:]
    if not rs:
        return "还没有记录 —— 说明这段时间没往外出过请求。"
    return "\n\n".join(r.render() for r in rs)


def dump_plain(last: int = 10) -> str:
    """同上，但不带缩进，适合塞进 QQ 消息。"""
    return dump(last)


def clear() -> None:
    with _lock:
        _records.clear()


def count() -> int:
    with _lock:
        return len(_records)


# ────────────── 打码 ──────────────

def _mask_secret(v: str) -> str:
    """开头像 token / cookie 的值只留前后几位。"""
    if len(v) <= 12:
        return v
    low = v.lower()
    if any(k in low for k in ("bearer", "token")) or len(v) > 40:
        return v[:4] + "…" + v[-4:]
    return v[:200]


def _mask_body(body: str) -> str:
    """body 里手机号与验证码打码。"""
    import re as _re
    t = body
    # 11 位手机号
    t = _re.sub(r"\b(1[3-9]\d)\d{4}(\d{4})\b", r"\1****\2", t)
    # verify / code 参数
    t = _re.sub(r"(verify|code|password)=([^&]{2,})", r"\1=***", t)
    return t[:200]


def _short_url(u: str) -> str:
    """URL 太长只留 host + path，query 截掉（里面可能有 token）。"""
    from urllib.parse import urlparse
    try:
        p = urlparse(u)
        s = (p.netloc or "") + (p.path or "")
        return s or u[:80]
    except Exception:
        return u[:80]
