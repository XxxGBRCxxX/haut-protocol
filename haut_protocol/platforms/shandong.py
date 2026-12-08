"""
**闪动校园（com.huachenjie.shandong_school_pro）协议实现**（2026-12-02 从 07 项目的实测记录迁来）。

## 只做到哪

| 能力 | 状态 |
| --- | --- |
| 签名 `sign`（AES-256-CBC + swap8） | ✅ 与 EasyRun / 07 项目逐字节一致，单测钉着 |
| 字段加密 / 解密（AES-256-CBC，base64） | ✅ |
| 滑块坐标 `pointJson`（AES-128-ECB） | ✅（含 `trunc(rawX-6.5)+16.5` 的顺序坑） |
| 公共参数、请求头、登录四步的**请求体构造** | ✅（可离线预览，不发一个字节） |
| 登录 / 校验会话 / 阳光跑规则 / 记录列表（真发请求） | ✅ |
| **提交跑步记录** | ❌ 没做。07 项目里那套「起跑 → 分步上传 → 完赛」要围栏、打卡点、人脸与五套数据，属于业务编排，不是一个协议函数；这里只给签名与字段加密，够别的程序自己拼 |

## 三个容易踩错的点（都是真服务器验出来的）

1. **两把 key 别混**：`sign` 用种子串补零到 32 字节（默认 `Z3MDTC9JATA1SSYB`），
   字段加密用 `F44B0282BEA83557`。混用的表现是 `1604 密码不正确`。
2. **sign 算的是「紧凑 JSON 原文」**：body 一旦重新序列化（空格、浮点 `15` vs `15.0`），签名就对不上。
   所以这里的 builder 一律返回**字符串**，调用方要原样发出去。
3. **时间戳是字符串**，不是数字；`timestamp` 参与签名。

## 参考

- `07-shandong-run/lib/crypto.js`（实测版实现）
- `协议文档/03-闪动校园协议.md`、`06-闪动提交可行性实测.md`
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import time
from dataclasses import dataclass
from typing import Any, Optional

from ..core import aes, errors
from ..core.http import HttpClient, HttpError
from ..core.result import Failed, NeedLogin, Ok, Rejected, Result

# ────────────────────────── 常量 ──────────────────────────

BASE = "https://api.huachenjie.com/run-front"

#: 闪动的签名与字段加密都用这个 IV（不是随机 IV，写死）
IV = b"01234ABCDEF56789"

#: 签名种子。**按协议版本不同**（这一条最容易被抄错）：
#: - 8.7.9 / 8.8.1（当前基线，`environment=9`）：``Z3MDTC9JATA1SSYB``
#: - 同一代但 `environment=10`：``STnuKS6lwrCo4OSSJup7sEMZ5SZYMNcq``
#: - 8.7.7 那一代（07 项目里的实现）：``RHXL092CDOYTQJVP``
SIGN_SEED = "Z3MDTC9JATA1SSYB"
SIGN_SEED_ENV10 = "STnuKS6lwrCo4OSSJup7sEMZ5SZYMNcq"
SIGN_SEED_877 = "RHXL092CDOYTQJVP"

#: 敏感字段加密用的 key（16 字节，补零到 32）
FIELD_SEED = "F44B0282BEA83557"

#: 滑块坐标加密用的 key（AES-128-ECB）
CAPTCHA_SEED = "Ukp3hmSe7BmMcgbE"

DEFAULT_VERSION = "8.7.9"
DEFAULT_BUILD = "26101910"
APP_CODE = "SD001"

PATHS = {
    "loginCheck": "/auth/loginCheck",
    "captchaGet": "/captcha/get",
    "captchaCheck": "/captcha/check",
    "loginPassword": "/auth/loginPassword",
    "validate": "/queryCommonUserInfo",
    "sunRule": "/run/checkSunRunConfig",
    "fences": "/school/filterUsableFence",
    "plans": "/run/plan/selectList",
    "records": "/run/pageSunRunRecord",
}

#: 服务端业务码 → 人话（节选；认不出的照抄原文，见 [errors.explain]）
CODE_HINTS = {
    1002: "参数校验没过，先核对 body 字段与 sign",
    1004: "通用兜底，多半也是参数或签名",
    1006: "手速太快：两次请求之间至少隔 1.4 秒",
    1101: "滑块没过，重新取一张",
    1503: "会话失效，重新登录",
    1510: "设备验签失败（2.0.9 短信链要设备级签名，纯 HTTP 复刻不出来）",
    1516: "这条接口要登录会话（token + satoken 都要带）",
    1532: "设备今天换得太频繁，被当日封禁",
    1533: "这个账号本学期登录过的设备太多",
    1537: "设备被本学期封禁",
    1604: "密码不正确（也可能是 sign key 用错了）",
}


# ────────────────────────── 签名 ──────────────────────────

def sign_key(seed: str = SIGN_SEED) -> bytes:
    """签名 key：种子串右补 ``\\0`` 到 32 字节（AES-256）。"""
    return seed.encode("utf-8").ljust(32, b"\x00")


def swap8(hexstr: str) -> str:
    """64 位十六进制串的前 8 位挪到末尾：``hex[56:] + hex[8:56] + hex[:8]``。"""
    if len(hexstr) != 64:
        raise ValueError("swap8 只接 64 位十六进制串（现在是 %d 位）" % len(hexstr))
    return hexstr[56:] + hexstr[8:56] + hexstr[:8]


def sign(body: str, seed: str = SIGN_SEED) -> str:
    """
    请求签名。

    ``sign = base64(AES-256-CBC(pkcs7(swap8(sha256hex(body)))))``

    :param body: **原样要发出去的紧凑 JSON 字符串**（不是 dict —— dict 重新序列化会改字节）
    :param seed: 签名种子，默认当前基线那一档；8.7.7 那一代传 [SIGN_SEED_877]
    """
    digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
    return aes.cbc_b64(sign_key(seed), IV, swap8(digest))


def field_key() -> bytes:
    return FIELD_SEED.encode("utf-8").ljust(32, b"\x00")


def encrypt_field(text: str) -> str:
    """敏感字段（password / phone / schoolName）加密：AES-256-CBC → base64。"""
    return aes.cbc_b64(field_key(), IV, text)


def decrypt_field(b64: str) -> str:
    """回包里的 schoolName / userName 用同一把 key 解；解不开抛 ``ValueError``。"""
    return aes.b64_cbc_decrypt_text(field_key(), IV, b64)


# ────────────────────────── 滑块 ──────────────────────────

def point_json(raw_x: float, y: int = 15) -> str:
    """
    ``captcha/check`` 要的 pointJson 明文。

    ``x = trunc(rawX - 6.5) + 16.5`` —— **先减再取整再加**，顺序换了服务端就不认（实测）。
    整数就不带小数点（Go 那边也是这样输出的）。
    """
    n = int(raw_x - 6.5) + 16.5
    # 与 07 的 JS 实现逐字对齐：两个值都按浮点输出（``15.0`` 不能写成 ``15``）
    return '{"x":' + repr(float(n)) + ',"y":' + repr(float(int(y))) + "}"


def point_cipher(raw_x: float, y: int = 15) -> str:
    """pointJson 原文再 AES-128-ECB（PKCS7）base64 —— 提交给 captcha/check 的就是它。"""
    key = CAPTCHA_SEED.encode("utf-8")
    return base64.b64encode(aes.ecb_encrypt(key, point_json(raw_x, y).encode("utf-8"))).decode("ascii")


# ────────────────────────── 请求体 ──────────────────────────

def device_id() -> str:
    """16 位 hex 设备号。**换一次就消耗一次设备计数**，别反复换。"""
    return os.urandom(8).hex()


def compact(obj: dict) -> str:
    """紧凑 JSON（签名对的就是这段字节）。"""
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def user_agent(version: str = DEFAULT_VERSION, brand: str = "xiaomi", android: str = "14") -> str:
    return "ShanDong/%s (%s;Android %s)" % (version, brand.lower(), android)


def common_body(
    device: str,
    ts_ms: Optional[int] = None,
    version: str = DEFAULT_VERSION,
    build: str = DEFAULT_BUILD,
    model: str = "samsung|SM-A5460",
    brand: str = "samsung",
    system: str = "13",
    channel: str = "xiaomi",
) -> dict:
    """公共参数（顺序按抓包；``timestamp`` 是**字符串**）。"""
    return {
        "appVersion": version,
        "buildVersion": build,
        "appCode": APP_CODE,
        "deviceId": device,
        "platform": "2",
        "modelName": model,
        "systemVersion": system,
        "channel": channel,
        "timestamp": str(int(ts_ms if ts_ms is not None else time.time() * 1000)),
    }


def login_check_body(login_name: str, device: str, ts_ms: Optional[int] = None) -> str:
    p = common_body(device, ts_ms)
    p["loginName"] = encrypt_field(login_name)
    return compact(p)


def login_password_body(login_name: str, password: str, captcha_point: str,
                        device: str, ts_ms: Optional[int] = None) -> str:
    """
    登录最后一步。

    :param password: **明文**密码，这里统一加密（不接受的调用方自己传密文）
    :param captcha_point: 第 3 步 ``captcha/check`` 提交的那个 pointJson **原文**（不是密文）
    """
    p = common_body(device, ts_ms)
    p["loginName"] = encrypt_field(login_name)
    p["password"] = encrypt_field(password)
    p["captchaPoint"] = captcha_point
    return compact(p)


def headers_for(body: Optional[str], token: str = "", satoken: str = "",
                version: str = DEFAULT_VERSION, path: str = "", app: str = "run-front",
                seed: str = SIGN_SEED) -> dict:
    """
    请求头。

    GET（``body is None``）不需要 sign；POST 一定要。
    ``api`` / ``v`` 取路径前两段（``/run/checkSunRunConfig`` → ``api=run``、``v=checkSunRunConfig``）。
    """
    h = {
        "User-Agent": user_agent(version),
        "Accept-Encoding": "gzip",
        "Origin": "https://api.huachenjie.com",
        "Referer": "https://api.huachenjie.com/",
    }
    if body is not None:
        h["Content-Type"] = "application/json; charset=utf-8"
        h["sign"] = sign(body, seed)
        segs = path.strip("/").split("/")
        if len(segs) >= 2:
            h["app"] = app
            h["api"] = segs[0]
            h["v"] = segs[1]
        h["pv"] = "2"
        h["e"] = "1"
        h["k"] = ""
    if token:
        h["Authorization"] = token
    if satoken:
        h["satoken"] = satoken
    return h


# ────────────────────────── 客户端 ──────────────────────────

@dataclass
class Session:
    token: str = ""
    satoken: str = ""
    device: str = ""
    school_code: str = ""

    def usable(self) -> bool:
        return bool(self.token)


class Client:
    """只做「登录 + 读」的客户端。提交跑步不在这一版（见模块头）。"""

    def __init__(self, session: Optional[Session] = None, http: Optional[HttpClient] = None,
                 version: str = DEFAULT_VERSION, seed: str = SIGN_SEED):
        self.session = session or Session(device=device_id())
        self.http = http or HttpClient()
        self.version = version
        self.seed = seed

    # -- 内部 --
    def _post(self, key: str, body: str) -> Result[Any]:
        path = PATHS[key]
        try:
            resp = self.http.post_json(
                BASE + path, json.loads(body),
                headers_for(body, self.session.token, self.session.satoken, self.version, path,
                            seed=self.seed),
            )
        except HttpError as e:
            return Failed(e.message, e)
        return self._parse(resp.status, resp.body)

    def _get(self, key: str, query: str = "") -> Result[Any]:
        path = PATHS[key] + (("?" + query) if query else "")
        try:
            resp = self.http.get(
                BASE + path,
                headers_for(None, self.session.token, self.session.satoken, self.version, path),
            )
        except HttpError as e:
            return Failed(e.message, e)
        return self._parse(resp.status, resp.body)

    def _parse(self, status: int, text: str) -> Result[Any]:
        if status >= 500:
            return Failed("服务端回了 HTTP %d：%s" % (status, text[:120]))
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            head = text.strip()[:100].replace("\n", " ")
            return Failed("回包不是 JSON（开头是「%s」）—— 多半被 WAF 拦了" % head)
        if not isinstance(data, dict):
            return Failed("回包不是对象：%s" % str(data)[:80])
        code = data.get("code", 0)
        msg = str(data.get("message") or data.get("msg") or "")
        if code in (0, 200):
            return Ok(data.get("data"))
        code_int = int(code) if isinstance(code, int) else -1
        if code_int in (1503, 1516):
            return NeedLogin(msg or "会话失效，重新登录")
        advice = CODE_HINTS.get(code_int)
        if advice:
            tail = ("\n（服务器原话：「" + msg + "」）") if msg else ""
            return Rejected(code_int, advice + tail)
        # 认不出的码：先把服务器原话交出去（不编「网络问题」）
        return Rejected(code_int, errors.explain(msg or "未知错误", errors.SHANDONG))

    # -- 登录四步 --
    def login_check(self, login_name: str) -> Result[Any]:
        return self._post("loginCheck", login_check_body(login_name, self.session.device))

    def captcha_get(self) -> Result[Any]:
        # 出题接口**不带公共参数、不带 sign**（实测）
        try:
            resp = self.http.post_json(
                BASE + PATHS["captchaGet"],
                {"captchaType": "blockPuzzle"},
                {"User-Agent": user_agent(self.version),
                 "Content-Type": "application/json; charset=utf-8"},
            )
        except HttpError as e:
            return Failed(e.message, e)
        return self._parse(resp.status, resp.body)

    def captcha_check(self, raw_x: float, captcha_token: str) -> Result[Any]:
        body = compact({"captchaType": "blockPuzzle",
                        "pointJson": point_cipher(raw_x),
                        "token": captcha_token})
        try:
            resp = self.http.post_json(
                BASE + PATHS["captchaCheck"], json.loads(body),
                {"User-Agent": user_agent(self.version),
                 "Content-Type": "application/json; charset=utf-8"},
            )
        except HttpError as e:
            return Failed(e.message, e)
        return self._parse(resp.status, resp.body)

    def login_password(self, login_name: str, password: str, raw_x: float,
                       captcha_token: str) -> Result[Session]:
        """完整最后一步：先 check 滑块，再提交密码。**中间要隔 ≥1.4 秒**（否则 1006）。"""
        point = point_json(raw_x)
        chk = self.captcha_check(raw_x, captcha_token)
        if not isinstance(chk, Ok):
            return chk  # type: ignore[return-value]
        body = login_password_body(login_name, password, point, self.session.device)
        r = self._post("loginPassword", body)
        if not isinstance(r, Ok):
            return r  # type: ignore[return-value]
        d = r.data if isinstance(r.data, dict) else {}
        self.session.token = str(d.get("token") or "")
        self.session.satoken = str(d.get("satoken") or "")
        self.session.school_code = str(d.get("schoolCode") or "")
        if not self.session.token:
            return Failed("登录回包没有 token，字段可能变了：%s" % str(d)[:120])
        return Ok(self.session)

    # -- 读 --
    def validate_session(self) -> Result[Any]:
        if not self.session.token:
            return NeedLogin("还没有登录")
        return self._get("validate")

    def sun_rule(self) -> Result[Any]:
        return self._post("sunRule", compact(common_body(self.session.device)))

    def fences(self, school_code: str = "") -> Result[Any]:
        sc = school_code or self.session.school_code
        body = compact({**common_body(self.session.device), "schoolCode": sc})
        return self._post("fences", body)

    def records(self, page: int = 1, size: int = 10) -> Result[Any]:
        body = compact({**common_body(self.session.device),
                        "pageNum": int(page), "pageSize": int(size)})
        return self._post("records", body)
