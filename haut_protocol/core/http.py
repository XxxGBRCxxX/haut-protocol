"""
HTTP 层。只用标准库，代理行为可显式控制。

## 代理为什么是要紧事

``urllib.request.urlopen`` **会读 HTTP_PROXY / HTTPS_PROXY**。部署机器上只要配了代理
（加速器、公司网关、翻墙工具都算），请求就从代理 IP 出去了。

胖乖的 WAF 对数据中心/代理 IP 段拦得比家用宽带严得多 —— 踩过一次：
本机直连回 ``{"code":0}``，部署后回一整个 WAF 兜底页，看着像「路径不存在」。

所以这一层默认 **NO_PROXY**，想走代理得显式传。
"""

from __future__ import annotations

import gzip
import io
import json
import socket
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional

from . import trace


class ProxyMode(str, Enum):
    """代理模式。"""

    #: 不走任何代理。默认。环境变量里的 HTTP_PROXY 也不会被读。
    NONE = "none"

    #: 走系统/环境变量里配的代理。只在明确需要时用。
    SYSTEM = "system"


class HttpError(Exception):
    """传输层失败。**不是**业务失败 —— 业务失败由上层翻译成 Rejected。"""

    def __init__(self, message: str, status: int = 0, body: str = "",
                 cause: Optional[BaseException] = None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.body = body
        self.cause = cause


@dataclass
class Response:
    """一次 HTTP 回包。"""

    status: int
    body: str
    headers: dict = field(default_factory=dict)

    def json(self) -> Any:
        """把 body 当 JSON 解析。不是 JSON 就抛 ``HttpError``（带原文片段）。"""
        t = self.body.strip()
        if not t:
            raise HttpError("回包是空的", status=self.status, body=self.body)
        try:
            return json.loads(t)
        except json.JSONDecodeError as e:
            head = t[:120].replace("\n", " ")
            if head.lower().startswith("<!doctype") or head.lower().startswith("<html"):
                raise HttpError(
                    "服务器回的是网页而不是数据（多半被 WAF 拦了，或者路径不对）",
                    status=self.status, body=self.body, cause=e) from e
            raise HttpError(
                "回包不是合法 JSON（开头是「" + head + "」）",
                status=self.status, body=self.body, cause=e) from e


class HttpClient:
    """一个尽量小的 HTTP 客户端。

    :param proxy: 代理模式，默认 ``NONE``
    :param timeout: 单次请求超时（秒）
    :param verify_tls: 是否校验证书。默认校验；关掉只用于抓包调试
    """

    def __init__(self, proxy: ProxyMode = ProxyMode.NONE, timeout: float = 20.0,
                 verify_tls: bool = True):
        self.timeout = timeout
        if proxy == ProxyMode.NONE:
            self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        else:
            self._opener = urllib.request.build_opener()

        if verify_tls:
            self._ctx = None
        else:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            self._ctx = ctx

        self._opener.addheaders = []

    # ---------- 公开方法 ----------

    def get(self, url: str, headers: Optional[dict] = None) -> Response:
        return self._do("GET", url, None, headers)

    def post_form(self, url: str, form: dict, headers: Optional[dict] = None) -> Response:
        """``application/x-www-form-urlencoded``。

        胖乖与学习通都是这一种 —— 用 JSON 体会被回「参数不正确」。
        """
        body = urllib.parse.urlencode({k: v for k, v in form.items() if v is not None})
        h = dict(headers or {})
        h.setdefault("Content-Type", "application/x-www-form-urlencoded; charset=UTF-8")
        return self._do("POST", url, body.encode("utf-8"), h)

    def post_json(self, url: str, payload: Any, headers: Optional[dict] = None) -> Response:
        """``application/json``。闪动用这一种。"""
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        h = dict(headers or {})
        h.setdefault("Content-Type", "application/json; charset=utf-8")
        return self._do("POST", url, body, h)

    # ---------- 内部 ----------

    def _do(self, method: str, url: str, body: Optional[bytes],
            headers: Optional[dict]) -> Response:
        req = urllib.request.Request(url, data=body, method=method)
        for k, v in (headers or {}).items():
            if v is not None and v != "":
                req.add_header(k, str(v))

        t0 = time.monotonic()
        hdrs_for_log = dict(headers or {})

        try:
            resp = self._opener.open(req, timeout=self.timeout)
            raw = resp.read()
            text = _decode(raw, resp.headers)
            ms = int((time.monotonic() - t0) * 1000)
            trace.add(method, url, resp.status, ms, hdrs_for_log,
                      body.decode("utf-8", "replace") if body else "", text)
            return Response(resp.status, text, dict(resp.headers))
        except urllib.error.HTTPError as e:
            # 4xx/5xx 也把 body 带回来 —— WAF 的兜底页就在这里
            raw = e.read() if e.fp else b""
            text = _decode(raw, e.headers)
            ms = int((time.monotonic() - t0) * 1000)
            trace.add(method, url, e.code, ms, hdrs_for_log,
                      body.decode("utf-8", "replace") if body else "", text)
            return Response(e.code, text, dict(e.headers or {}))
        except (urllib.error.URLError, socket.timeout, TimeoutError, OSError) as e:
            ms = int((time.monotonic() - t0) * 1000)
            reason = getattr(e, "reason", None) or e
            trace.add(method, url, 0, ms, hdrs_for_log,
                      body.decode("utf-8", "replace") if body else "",
                      error="连不上：" + str(reason))
            raise HttpError("连不上：" + str(reason), cause=e) from e

    def __repr__(self) -> str:
        return f"HttpClient(timeout={self.timeout})"


def _decode(raw: bytes, headers: Any) -> str:
    """按 Content-Encoding 解压，再按 UTF-8（容错）解码。"""
    if not raw:
        return ""

    enc = ""
    try:
        enc = (headers.get("Content-Encoding") or "").lower()
    except AttributeError:
        pass

    if "gzip" in enc:
        try:
            raw = gzip.GzipFile(fileobj=io.BytesIO(raw)).read()
        except OSError:
            pass
    elif "deflate" in enc:
        try:
            raw = zlib.decompress(raw)
        except zlib.error:
            try:
                raw = zlib.decompress(raw, -zlib.MAX_WBITS)
            except zlib.error:
                pass

    return raw.decode("utf-8", "replace")
