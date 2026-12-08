"""
**完美校园（17wanxiao）水电查询**（2026-12-02 迁入 09 包）。

这个平台是四个里最简单的：**不加密、不登录**，只要学号。但它的回包是**三层嵌套**，
而且「查不到这个学号」也回 `result:0 / 操作成功` —— 所以判成功不能看外层状态码，
要看 `body` 里到底有没有房间/读数。

## 只做到哪

| 能力 | 状态 |
| --- | --- |
| 请求 URL / 参数构造（含 `customercode=43` 与 URL 编码的 JSON） | ✅ 离线可验 |
| 三层回包解析、房间列表、水电读数 | ✅ 单测钉着 |
| 真查（一次 POST） | ✅ `Client.rooms` / `Client.detail`；不登录，但需要真实学号才有数据 |
| 提交类（充值 / 报修） | ❌ 没做：那是付钱/报修，不在只读工具里 |

## 三条实测结论（别当成可选项）

1. `customercode` 必须**小写** `43`（河南工大）；
2. `roomverify` 必须是**数字串**（传 "probe" 会回 `-1000213 接收数据异常`）；
3. 外层 `code_=0` 不代表查到东西 —— 对不存在的学号也回 0，房间列表为空。

## 参考

- `协议文档/04-完美校园协议.md`
"""

from __future__ import annotations

import json
import time
import urllib.parse
from typing import Any, Optional

from ..core.http import HttpClient, HttpError
from ..core.result import Failed, Ok, Rejected, Result

BASE = "https://xqh5.17wanxiao.com/smartWaterAndElectricityService/SWAEServlet"

#: 河南工大的学校代码（**必须小写**）
CUSTOMER_CODE = "43"

METHOD_ROOMS = "getbindroom"
METHOD_DETAIL = "h5_getstuindexpage"
COMMAND_DETAIL = "JBSWaterElecService"


def _param(obj: dict) -> str:
    """``param`` 是 URL 编码的紧凑 JSON。"""
    return urllib.parse.quote(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), safe="")


def rooms_url(account: str) -> str:
    """查这个学号绑定的房间。"""
    param = _param({"cmd": METHOD_ROOMS, "account": account})
    q = "param=" + param + "&customercode=" + CUSTOMER_CODE + "&method=" + METHOD_ROOMS
    return BASE + "?" + q


def detail_url(account: str, room_verify: str, ts: Optional[int] = None) -> str:
    """
    查某个房间的水电读数。

    :param room_verify: **数字串**（``rooms_url`` 返回里的 ``roomverify``）
    """
    if not str(room_verify).isdigit():
        raise ValueError("roomverify 必须是数字串（传文字会回 -1000213）")
    param = _param({
        "cmd": METHOD_DETAIL,
        "roomverify": str(room_verify),
        "account": account,
        "timestamp": str(int(ts if ts is not None else time.time() * 1000)),
    })
    q = ("param=" + param + "&customercode=" + CUSTOMER_CODE +
         "&method=" + METHOD_DETAIL + "&command=" + COMMAND_DETAIL)
    return BASE + "?" + q


# ────────────────────────── 解析 ──────────────────────────

def parse_envelope(text: str) -> Result[dict]:
    """
    剥三层：外层 JSON → ``body`` 字符串 → 里层 JSON。

    外层 ``code_`` 非 0 直接按失败返回；外层成功但 ``body`` 不是 JSON 时按「字段变了」报，
    **不拿空字典冒充成功**。
    """
    try:
        outer = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        head = (text or "").strip()[:100].replace("\n", " ")
        return Failed("回包不是 JSON（开头是「" + head + "」）—— 多半被 WAF 或网关拦了")
    if not isinstance(outer, dict):
        return Failed("回包不是对象：" + str(outer)[:80])
    code = outer.get("code_")
    msg = str(outer.get("message_") or "")
    if code not in (0, "0"):
        return Rejected(int(code) if isinstance(code, int) else -1, msg or "外层状态不是 0")
    body = outer.get("body")
    if isinstance(body, dict):
        return Ok(body)
    if not isinstance(body, str) or not body.strip():
        return Failed("外层成功了但 body 是空的（字段可能变了）")
    try:
        inner = json.loads(body)
    except json.JSONDecodeError:
        return Failed("body 不是 JSON（字段可能变了）：" + body[:120])
    return Ok(inner) if isinstance(inner, dict) else Failed("body 不是对象：" + str(inner)[:80])


def rooms_of(inner: dict) -> list[dict]:
    """
    从 ``getbindroom`` 的 body 里挑房间。

    见过的键：``roomlist`` / ``data`` / ``rooms``；每项至少有 ``roomverify``（或 ``roomid``）
    与一个可读名字（``roomname`` / ``room``）。**认不出就回空表**，不编房间号。
    """
    if not isinstance(inner, dict):
        return []
    raw = inner.get("roomlist") or inner.get("rooms") or inner.get("data")
    if isinstance(raw, dict):
        raw = raw.get("list") or raw.get("rooms")
    if not isinstance(raw, list):
        return []
    out = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        rv = str(item.get("roomverify") or item.get("roomid") or "").strip()
        if not rv.isdigit():
            continue
        name = str(item.get("roomname") or item.get("room") or item.get("name") or rv)
        out.append({"roomverify": rv, "name": name})
    return out


def readings_of(inner: dict) -> dict:
    """
    从 ``h5_getstuindexpage`` 的 body 里取水电读数。

    里层 ``result`` 不是 "0" 时把它的 ``message`` 原样带出来（例如 ``-1000213``）。
    读数键见过 ``sudong``/``remainMoney``/``useElec``/``useWater`` 等几种写法，
    **只取认得出的**，认不出的留空 —— 不拿 0 冒充「没用电」。
    """
    if not isinstance(inner, dict):
        return {}
    result = str(inner.get("result", "0"))
    if result not in ("0", "true"):
        return {"error": str(inner.get("message") or ("result=" + result))}
    out: dict[str, Any] = {}
    for key in ("sudong", "remainMoney", "balance", "useElec", "useWater",
                "elec", "water", "roomName", "roomname"):
        if key in inner and inner[key] not in (None, ""):
            out[key] = inner[key]
    # 有些部署把读数塞进一个 json 字符串
    for holder in ("data", "body"):
        v = inner.get(holder)
        if isinstance(v, str) and v.strip().startswith("{"):
            try:
                nested = json.loads(v)
            except json.JSONDecodeError:
                continue
            if isinstance(nested, dict):
                for key, val in nested.items():
                    out.setdefault(key, val)
    return out


# ────────────────────────── 客户端 ──────────────────────────

class Client:
    """两个只读查询。**不发任何写请求**（充值/报修不在本包）。"""

    def __init__(self, http: Optional[HttpClient] = None):
        self.http = http or HttpClient()

    def _post_url(self, url: str) -> Result[dict]:
        try:
            resp = self.http.post_form(url, {})
        except HttpError as e:
            return Failed(e.message, e)
        if resp.status >= 500:
            return Failed("服务端回了 HTTP %d：%s" % (resp.status, resp.body[:120]))
        return parse_envelope(resp.body)

    def rooms(self, account: str) -> Result[list]:
        account = (account or "").strip()
        if not account:
            return Rejected(400, "要给学号")
        r = self._post_url(rooms_url(account))
        if not isinstance(r, Ok):
            return r  # type: ignore[return-value]
        return Ok(rooms_of(r.data))

    def detail(self, account: str, room_verify: str) -> Result[dict]:
        account = (account or "").strip()
        if not account:
            return Rejected(400, "要给学号")
        try:
            url = detail_url(account, room_verify)
        except ValueError as e:
            return Rejected(400, str(e))
        r = self._post_url(url)
        if not isinstance(r, Ok):
            return r  # type: ignore[return-value]
        data = readings_of(r.data)
        if "error" in data:
            return Rejected(-1000213, str(data["error"]))
        if not data:
            return Failed("body 里没认出水电字段（可能字段改了）：" + json.dumps(r.data, ensure_ascii=False)[:120])
        return Ok(data)
