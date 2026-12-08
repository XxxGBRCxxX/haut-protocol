"""
胖乖生活协议。

## 这一份是怎么来的

协议本身是从**真实客户端**上抓出来的：路径、请求头、参数名、加密方式都对着实机流量核过。
下面每一条都注明了「怎么确认的」，不确定的地方明写「没验」。

## 三条硬事实

### 1. 请求体必须是表单，不是 JSON

真实客户端发的是 ``application/x-www-form-urlencoded;charset=UTF-8``。
用它发 JSON 体会回「参数不正确」—— 这个坑踩过一次，表现是「点了发验证码没反应」。

### 2. UA 越简越不容易被拦

实测 ``okhttp/3.14.9`` 能过，而伪装的
``QEUser/1.70.1 (com.qiekj.QEUser; build:1.1; iOS 17.6.1) Alamofire/5.6.4``
反而更容易吃 WAF 兜底页。越像「正常手机 App 的默认 OkHttp」越安全。

### 3. 登录用的参数名是 ``verify``，不是 ``code``

这一点最容易搞错。实机抓包里能看到 ``code=A0000Y`` 这种值，但那是**客户端本地编码**
过的串，不是明文验证码。真正提交给 ``/user/reg`` 的是 ``verify=<4位明文>``。

## 没验到的

- 开锁（``/goods/water/unlock``、``/goods/shower/unlock``）只确认了路径存在，
  **没有真的开过锁**——那会实际出水/出电，不该拿别人的机器试。
- ``/shop/list`` 的参数名还没对上。
"""

from __future__ import annotations

import hashlib
import json
import time
import urllib.parse
from dataclasses import dataclass
from typing import Any, Optional

from ..core import errors, HttpClient, HttpError, ProxyMode, Result
from ..core.result import Failed, NeedLogin, Ok, Rejected, of_code

# ────────────────────────── 常量 ──────────────────────────

BASE = "https://userapi.qiekj.com"

#: 客户端版本。跟实机一致。
APP_VERSION = "1.52.0"

#: 渠道。iOS 与 Android 都能通，这里用 Android（参数名 ``verify`` 是 Android 那套）。
CHANNEL = "android_app"

#: ``phoneBrand`` 字段。实机是具体机型，这里用一个常见的。
PHONE_BRAND = "Redmi"

#: UA。见模块文档第 2 条。
USER_AGENT = "okhttp/3.14.9"

#: 业务成功码。
CODE_OK = 0

#: 参数不对。
CODE_PARAM_BAD = 1

#: 没登录。
CODE_NOT_LOGIN = 2

#: 认作「要登录」的码。``1516`` 是闪动那边的习惯，胖乖不一定用，一起认着不吃亏。
LOGIN_CODES = (2,)

PATHS = {
    "send_code": "/common/sms/sendCode",
    "reg": "/user/reg",
    "user_info": "/user/getUserInfo",
    "nearby_shops": "/shop/nearby/list",
    "shop_points": "/appointNew/point/listByShopId",
    "near_machines": "/appointNew/near/newMachines",
    "latest_used": "/goods/latestUsed",
    "shop_list": "/shop/list",
    "water_sync": "/goods/water/sync",
    "shower_unlock": "/goods/shower/unlock",
    "water_unlock": "/goods/water/unlock",
}


# ────────────────────────── 数据结构 ──────────────────────────

@dataclass
class Account:
    """登录后拿到的账号信息。"""

    phone: str
    token: str
    user_id: str = ""
    nick: str = ""

    def to_dict(self) -> dict:
        return {"phone": self.phone, "token": self.token,
                "userId": self.user_id, "nick": self.nick}


@dataclass
class Shop:
    """一家店铺/网点。"""

    shop_id: str
    name: str
    distance_m: Optional[float] = None
    address: str = ""


@dataclass
class Machine:
    """一台设备。"""

    device_id: str
    name: str
    shop_id: str = ""
    #: 001 饮水 / 004 热水 / 002 淋浴 / 003 洗衣机（以实机枚举为准）
    category: str = ""
    online: Optional[bool] = None


# ────────────────────────── 客户端 ──────────────────────────

class PangguaiClient:
    """胖乖生活的协议客户端。

    :param token: 登录后拿到的 token；发码/登录时留空
    :param proxy: 代理模式，默认不走代理（见 core.http 的说明）

    用法::

        c = PangguaiClient()
        ok, msg = c.send_code("13800138000")
        acc = c.login_by_code("13800138000", "5617")
        c2 = PangguaiClient(token=acc.token)
        shops = c2.nearby_shops("34.83", "113.55")
    """

    def __init__(self, token: str = "", proxy: ProxyMode = ProxyMode.NONE,
                 timeout: float = 20.0):
        self.token = token
        self.http = HttpClient(proxy=proxy, timeout=timeout)

    # ---------- 底层 ----------

    def _headers(self) -> dict:
        h = {
            "Host": "userapi.qiekj.com",
            "Accept": "*/*",
            "Version": APP_VERSION,
            "channel": CHANNEL,
            "phoneBrand": PHONE_BRAND,
            "Accept-Language": "zh-Hans-CN;q=1.0",
            "Connection": "keep-alive",
            "User-Agent": USER_AGENT,
            "timestamp": str(int(time.time() * 1000)),
        }
        if self.token:
            h["Authorization"] = self.token
        return h

    def call(self, path: str, form: dict) -> Result:
        """打一条接口，把回包翻成 ``Result``。"""
        url = BASE + path
        try:
            resp = self.http.post_form(url, form, self._headers())
        except HttpError as e:
            return Failed(e.message, e)

        try:
            data = resp.json()
        except HttpError as e:
            # HTTP 非 2xx 时优先说状态码
            if resp.status >= 400:
                return Failed("HTTP " + str(resp.status) + "：" + e.message, e)
            return Failed(e.message, e)

        if not isinstance(data, dict):
            return Failed("回包不是对象：" + str(data)[:80])

        return of_code(data.get("code"), data.get("msg") or "", data.get("data"),
                       ok_code=CODE_OK, login_codes=LOGIN_CODES)

    # ---------- 发码与登录 ----------

    def send_code(self, phone: str) -> Result:
        """发短信验证码。

        成功时 ``data`` 是 ``None`` —— 这条接口不回业务数据。
        """
        p = (phone or "").strip()
        if len(p) != 11 or not p.isdigit():
            return Rejected(400, "手机号要 11 位数字")

        r = self.call(PATHS["send_code"], {"phone": p, "template": "reg"})
        if isinstance(r, Rejected):
            return Rejected(r.code, errors.explain(r.message, errors.PANGGUAI_SEND_CODE),
                            r.raw)
        if isinstance(r, Failed):
            return r
        return r

    def login_by_code(self, phone: str, code: str) -> Result:
        """用短信验证码登录。成功时 ``data`` 是 ``Account``。

        **参数名是 ``verify``**，不是 ``code``。见模块文档第 3 条。
        """
        p = (phone or "").strip()
        c = (code or "").strip()
        if len(p) != 11:
            return Rejected(400, "手机号要 11 位数字")
        if not c:
            return Rejected(400, "验证码不能为空")

        r = self.call(PATHS["reg"], {"channel": CHANNEL, "phone": p, "verify": c})
        if isinstance(r, Rejected):
            return Rejected(r.code, errors.explain(r.message, errors.PANGGUAI_LOGIN),
                            r.raw)
        if isinstance(r, Failed):
            return r
        if isinstance(r, NeedLogin):
            return r

        d = r.data or {}
        token = ""
        if isinstance(d, dict):
            token = str(d.get("token") or "")
        if not token:
            return Failed("服务器回了数据但没有 token，字段可能变了：" + str(d)[:120])

        self.token = token
        acc = Account(
            phone=p,
            token=token,
            user_id=str(d.get("userId") or d.get("uid") or ""),
            nick=str(d.get("nickName") or d.get("nick") or ""),
        )
        return Ok(acc)

    # ---------- 查询 ----------

    def user_info(self) -> Result:
        """当前账号的资料。"""
        return self.call(PATHS["user_info"], {})

    def nearby_shops(self, latitude: str = "", longitude: str = "") -> Result:
        """附近店铺。经纬度可选，不给就按定位默认值。"""
        form: dict = {}
        if latitude:
            form["latitude"] = latitude
        if longitude:
            form["longitude"] = longitude
        r = self.call(PATHS["nearby_shops"], form)
        if isinstance(r, Ok):
            return Ok(_as_list(r.data, "shopList", "list", "records"))
        return r

    def shop_points(self, shop_id: str) -> Result:
        """某家店里的设备点。``shop_id`` 就是店铺编号。"""
        sid = (shop_id or "").strip()
        if not sid:
            return Rejected(400, "先给我店铺编号")
        r = self.call(PATHS["shop_points"], {"shopId": sid})
        if isinstance(r, Ok):
            return Ok(_as_list(r.data, "pointList", "list", "records"))
        return r

    def latest_used(self, category: str = "001") -> Result:
        """最近用过的设备。``category`` 001 饮水 / 004 热水 / 002 淋浴 / 003 洗衣机。"""
        r = self.call(PATHS["latest_used"], {"categoryCode": category})
        if isinstance(r, Ok):
            return Ok(_as_list(r.data, "machineList", "list", "records"))
        return r

    def shop_list(self, school_id: str = "") -> Result:
        """学校下的店铺列表。

        **参数名还没对上** —— ``schoolId`` / ``pageNum`` / ``pageSize`` 单独或组合
        都试过，服务器一直回参数不对。这里照原样发，失败时上层照实说。
        """
        form: dict = {"pageNum": "1", "pageSize": "50"}
        if school_id:
            form["schoolId"] = school_id
        return self.call(PATHS["shop_list"], form)


# ────────────────────────── 小工具 ──────────────────────────

def _as_list(data: Any, *keys: str) -> list:
    """从回包里取列表。``data`` 本身是 list 就直接用，是 dict 就按 keys 找。"""
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for k in keys:
            v = data.get(k)
            if isinstance(v, list):
                return v
        # 再退一层：data 里可能套了一层
        for v in data.values():
            if isinstance(v, list):
                return v
    return []


def mask(text: str) -> str:
    """手机号打码：138****8000。"""
    t = (text or "").strip()
    if len(t) == 11 and t.isdigit():
        return t[:3] + "****" + t[-4:]
    return t
