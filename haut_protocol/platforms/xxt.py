"""
**学习通（超星）协议构件**（2026-12-02 迁入 09 包）。

## 只做到哪

| 能力 | 状态 |
| --- | --- |
| 登录密码加密（AES-128/ECB/PKCS7 → 小写 hex） | ✅ 与网页版逐字节一致，单测钉着 |
| 签到 `enc`（同一把 key，JSON 七字段按固定顺序） | ✅ |
| `fanyalogin` 表单、活动列表 / 签到 / 预签到的 URL 构造 | ✅（离线可验） |
| 活动列表回包解析、签到类型判定 | ✅（与 App 的 `XxtSignList.isSign` 同一口径） |
| 真登录 / 真签到 | ❌ 需要真账号的 cookie 与被老师点开的签到活动；本包不带账号、不替你点 |

## 为什么这两处加密必须逐字节一致

差一个字节服务端就回「签到失败」，**而且不告诉你差在哪**。
所以密钥、模式（ECB）、填充（PKCS7）、输出编码（小写 hex）四样都不能改；
`tests/test_xxt.py` 里钉着固定输入的期望值，改实现会红。

## 参考

- `04-haut-assistant/.../xxt/XxtCrypto.kt`（Kotlin 实现，同一套常量）
- `协议文档/02-学习通协议.md`、`07-学习通签到接口实测纠正.md`
"""

from __future__ import annotations

import json
import urllib.parse
from typing import Any, Iterable, Optional

from ..core import aes, errors

# ────────────────────────── 常量 ──────────────────────────

#: 网页版 login.js 里的固定密钥（16 字节，正好 AES-128）
KEY = b"u2oh6Vu^HWe4_AES"

HOST = "https://mobilelearn.chaoxing.com"
PASSPORT = "https://passport2.chaoxing.com"

#: 登录 / 签到用的两个 UA（抓包里就是这两串，换成浏览器的会被判异常）
NATIVE_UA = (
    "Mozilla/5.0 (Linux; Android 14; wv) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Version/4.0 Chrome/127.0.6533.103 Mobile Safari/537.36 "
    "(schild:c3a2f4e8b1d5a6970e8f2c4b6a9d1e37) (device:Pixel 7) "
    "Language/zh-CN com.ssreader.ChaoXingStudy/ChaoXingStudy_7.0.4_android_phone"
)
IOS_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 16_0_3 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Mobile/15E148 (schild:eaf4fb193ec970c0a9775e2a27b0232b) "
    "(device:iPhone11,2) Language/zh-Hans "
    "com.ssreader.ChaoXingStudy/ChaoXingStudy_3_6.0.2_ios_phone_202209281930_99 "
    "(@Kalimdor)_1665876591620212942"
)

PATHS = {
    "login": "/fanyalogin",
    "activeList": "/v2/apis/active/student/activelist",
    "activeList2": "/ppt/activeAPI/taskactivelist",
    "preSign": "/widget/sign/pcStuSignController/preSign",
    "stuSign": "/pptSign/stuSignajax",
    "activeInfo": "/v2/apis/active/getPPTActiveInfo",
}


# ────────────────────────── 加密 ──────────────────────────

def encrypt_password(password: str) -> str:
    """登录密码：AES-128/ECB/PKCS7 → 小写 hex。"""
    return aes.ecb_hex(KEY, password)


def _esc(s: str) -> str:
    return (s.replace("\\", "\\\\").replace('"', '\\"')
            .replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t"))


def enc(lat: str, lon: str, uid: str, fid: str, name: str, address: str, active_id: str) -> str:
    """
    签到请求里的 ``enc``：七个字段按**固定顺序**拼 JSON，再 AES/ECB → hex。

    顺序（``lat, lon, uid, fid, name, address, activeId``）也要一致 —— 服务端按原串校验。
    """
    body = (
        '{"lat":"' + _esc(lat) + '",'
        '"lon":"' + _esc(lon) + '",'
        '"uid":"' + _esc(uid) + '",'
        '"fid":"' + _esc(fid) + '",'
        '"name":"' + _esc(name) + '",'
        '"address":"' + _esc(address) + '",'
        '"activeId":"' + _esc(active_id) + '"}'
    )
    return aes.ecb_hex(KEY, body)


def fanyalogin_form(uname: str, password: str, fid: str = "-1") -> dict:
    """老登录口的表单。``password`` 这里统一加密（调用方给明文）。"""
    return {
        "uname": uname,
        "password": encrypt_password(password),
        "fid": fid,
        "t": "true",
        "forbidotherlogin": "0",
    }


# ────────────────────────── URL 构造 ──────────────────────────

def active_list_url(course_id: str, class_id: str, fid: str = "0") -> str:
    q = urllib.parse.urlencode({
        "fid": fid, "courseId": course_id, "classId": class_id,
        "showNotStartedActive": "0",
    })
    return HOST + PATHS["activeList"] + "?" + q


def pre_sign_url(active_id: str) -> str:
    return HOST + PATHS["preSign"] + "?" + urllib.parse.urlencode({"activeId": active_id})


def sign_query(
    active_id: str, uid: str, fid: str, name: str, address: str,
    lat: str = "", lon: str = "", app_type: str = "15",
) -> str:
    """签到查询串（``lat``/``lon`` 留空就不带，位置签到必须带）。"""
    params = {
        "activeId": active_id,
        "uid": uid,
        "fid": fid,
        "name": name,
        "appType": app_type,
        "address": address,
    }
    if lat and lon:
        params["latitude"] = lat
        params["longitude"] = lon
    params["enc"] = enc(lat, lon, uid, fid, name, address, active_id)
    return urllib.parse.urlencode(params)


def sign_url(
    active_id: str, uid: str, fid: str, name: str, address: str,
    lat: str = "", lon: str = "",
) -> str:
    return HOST + PATHS["stuSign"] + "?" + sign_query(active_id, uid, fid, name, address, lat, lon)


# ────────────────────────── 解析 ──────────────────────────

def is_sign_activity(type_raw: Any, title: str = "") -> bool:
    """
    这条活动是不是签到。

    与 App 的 `AutoSignReceiver.signActsOf` **同一判据**：``activeType`` 是 2 / 42 / 45，
    或标题里带「签到」二字。改一边必须改另一边。
    """
    t = str(type_raw or "").strip()
    if t in ("2", "42", "45"):
        return True
    return "签到" in (title or "")


def parse_active_list(payload: Any) -> list[dict]:
    """
    解析活动列表回包。

    认两种层级：``data.activeList`` 与 ``data.list``；条目字段名见过三种写法
    （``id/activeId``、``nameOne/name/title``、``activeType/type``）。
    **认不出的条目丢掉，不猜**。
    """
    if not isinstance(payload, dict):
        return []
    data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    arr = data.get("activeList") or data.get("list") or []
    out: list[dict] = []
    if not isinstance(arr, Iterable):
        return out
    for item in arr:
        if not isinstance(item, dict):
            continue
        aid = str(item.get("id") or item.get("activeId") or "").strip()
        if not aid:
            continue
        title = str(item.get("nameOne") or item.get("name") or item.get("title") or "")
        type_raw = item.get("activeType") or item.get("type")
        out.append({
            "id": aid,
            "title": title,
            "type": str(type_raw or ""),
            "is_sign": is_sign_activity(type_raw, title),
        })
    return out


def explain_failure(raw: str) -> str:
    """把学习通的原话归类（认不出照抄，见 core.errors）。"""
    return errors.explain(raw, errors.CHAOXING)


def json_lines(text: str) -> Optional[dict]:
    """把回包文本解成 dict（不是 JSON 回 None，调用方自己决定怎么报）。"""
    try:
        v = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return None
    return v if isinstance(v, dict) else None
