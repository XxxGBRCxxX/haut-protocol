"""
haut_protocol 的自测。不联网的那部分跑得飞快，联网那部分会自动跳过。

跑::

    python tests/test_core.py

只用标准库 ``unittest``，不引 pytest。
"""

from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from haut_protocol.core import NeedLogin, Ok, Rejected, Failed, explain  # noqa: E402
from haut_protocol.core.errors import (  # noqa: E402
    CHAOXING, PANGGUAI_LOGIN, PANGGUAI_SEND_CODE, SHANDONG,
)
from haut_protocol.core.result import of_code  # noqa: E402
from haut_protocol.core import HttpClient, HttpError, ProxyMode  # noqa: E402
from haut_protocol.platforms import pangguai  # noqa: E402


class TestResult(unittest.TestCase):
    """四种结果类型的语义。"""

    def test_ok(self):
        r = Ok({"a": 1})
        self.assertTrue(r.ok)
        self.assertEqual(r.data, {"a": 1})
        self.assertEqual(r.unwrap(), {"a": 1})

    def test_needlogin(self):
        r = NeedLogin("去登录")
        self.assertFalse(r.ok)
        self.assertEqual(r.hint, "去登录")

    def test_rejected(self):
        r = Rejected(2002, "额度用完")
        self.assertFalse(r.ok)
        self.assertEqual(r.code, 2002)
        self.assertIn("2002", str(r))

    def test_failed(self):
        r = Failed("连不上")
        self.assertFalse(r.ok)
        self.assertIn("连不上", str(r))

    def test_unwrap_非ok会抛(self):
        with self.assertRaises(RuntimeError):
            Rejected(1, "x").unwrap()

    def test_of_code_成功(self):
        r = of_code(0, "成功", {"x": 1})
        self.assertIsInstance(r, Ok)

    def test_of_code_要登录(self):
        r = of_code(2, "请先登录", None)
        self.assertIsInstance(r, NeedLogin)

    def test_of_code_被拒(self):
        r = of_code(2002, "太频繁", None)
        self.assertIsInstance(r, Rejected)
        self.assertEqual(r.code, 2002)

    def test_of_code_code不是数字(self):
        r = of_code("abc", "x", None)
        self.assertIsInstance(r, Failed)

    def test_of_code_自定义登录码(self):
        # 闪动用 1516 表示没登录
        r = of_code(1516, "请登录后操作", None, login_codes=(1516,))
        self.assertIsInstance(r, NeedLogin)


class TestErrors(unittest.TestCase):
    """错误归类。**认不出必须照抄原文**。"""

    def test_额度用完(self):
        out = explain("今日获取验证码已达上限", PANGGUAI_SEND_CODE)
        self.assertIn("明天", out)
        self.assertIn("今日获取验证码已达上限", out)   # 原文一定要带上

    def test_太频繁(self):
        out = explain("获取太频繁，请稍后再试", PANGGUAI_SEND_CODE)
        self.assertIn("60 秒", out)

    def test_未注册(self):
        self.assertIn("没注册", explain("这个号未注册", PANGGUAI_SEND_CODE))

    def test_认不出就照抄(self):
        raw = "某个谁也没见过的错误"
        self.assertEqual(explain(raw, PANGGUAI_SEND_CODE), raw)

    def test_空串(self):
        self.assertEqual(explain("", PANGGUAI_SEND_CODE), "")

    def test_登录_验证码错(self):
        self.assertIn("验证码不对", explain("验证码错误", PANGGUAI_LOGIN))

    def test_闪动_要登录(self):
        self.assertIn("重新登录", explain("请登录后操作！", SHANDONG))

    def test_学习通_已签到(self):
        self.assertIn("签过", explain("您已签到", CHAOXING))

    def test_顺序有意义_先匹配具体的(self):
        # 「今日获取验证码已达上限」同时含「已达上限」和更具体的整句，
        # 必须命中前者（建议里带「明天」而不是笼统的「额度用完」）
        out = explain("今日获取验证码已达上限", PANGGUAI_SEND_CODE)
        self.assertIn("这个号", out)


class TestHttp(unittest.TestCase):
    """HTTP 层。不联网的几条。"""

    def test_默认不走代理(self):
        c = HttpClient()
        self.assertEqual(c.timeout, 20.0)

    def test_可以指定超时(self):
        c = HttpClient(timeout=5)
        self.assertEqual(c.timeout, 5.0)

    def test_Response_空body会抛(self):
        from haut_protocol.core.http import Response
        r = Response(200, "")
        with self.assertRaises(HttpError):
            r.json()

    def test_Response_HTML会说是网页(self):
        from haut_protocol.core.http import Response
        r = Response(200, "<!DOCTYPE html><html>...")
        with self.assertRaises(HttpError) as cm:
            r.json()
        self.assertIn("网页", str(cm.exception))

    def test_Response_非法JSON(self):
        from haut_protocol.core.http import Response
        r = Response(200, "not json at all")
        with self.assertRaises(HttpError) as cm:
            r.json()
        self.assertIn("不是合法 JSON", str(cm.exception))

    def test_Response_正常JSON(self):
        from haut_protocol.core.http import Response
        self.assertEqual(Response(200, '{"a":1}').json(), {"a": 1})


class TestPangguaiPure(unittest.TestCase):
    """胖乖里不需要联网的部分。"""

    def test_常量(self):
        self.assertEqual(pangguai.CHANNEL, "android_app")
        self.assertEqual(pangguai.APP_VERSION, "1.52.0")
        self.assertEqual(pangguai.USER_AGENT, "okhttp/3.14.9")

    def test_路径(self):
        self.assertEqual(pangguai.PATHS["send_code"], "/common/sms/sendCode")
        self.assertEqual(pangguai.PATHS["reg"], "/user/reg")

    def test_手机号太短被拒(self):
        r = pangguai.PangguaiClient().send_code("123")
        self.assertIsInstance(r, Rejected)
        self.assertIn("11 位", r.message)

    def test_手机号带字母被拒(self):
        r = pangguai.PangguaiClient().send_code("1380013800a")
        self.assertIsInstance(r, Rejected)

    def test_登录_手机号空(self):
        r = pangguai.PangguaiClient().login_by_code("", "")
        self.assertIsInstance(r, Rejected)

    def test_登录_验证码空(self):
        r = pangguai.PangguaiClient().login_by_code("13800138000", "")
        self.assertIsInstance(r, Rejected)
        self.assertIn("验证码", r.message)

    def test_查设备_没给店铺号(self):
        r = pangguai.PangguaiClient(token="t").shop_points("")
        self.assertIsInstance(r, Rejected)

    def test_mask(self):
        self.assertEqual(pangguai.mask("13800138000"), "138****8000")
        self.assertEqual(pangguai.mask("123"), "123")
        self.assertEqual(pangguai.mask(""), "")

    def test_as_list_直接是list(self):
        self.assertEqual(pangguai._as_list([1, 2]), [1, 2])

    def test_as_list_按key找(self):
        self.assertEqual(pangguai._as_list({"shopList": [1]}, "shopList"), [1])

    def test_as_list_兜底找第一个list(self):
        self.assertEqual(pangguai._as_list({"x": [9]}, "nope"), [9])

    def test_as_list_找不到回空(self):
        self.assertEqual(pangguai._as_list({"x": 1}, "nope"), [])

    def test_Account_to_dict(self):
        a = pangguai.Account(phone="13800138000", token="tk", user_id="42")
        d = a.to_dict()
        self.assertEqual(d["token"], "tk")
        self.assertEqual(d["userId"], "42")


class TestPangguaiLive(unittest.TestCase):
    """真联网的几条。``HAUT_OFFLINE=1`` 时跳过。"""

    @classmethod
    def setUpClass(cls):
        cls.offline = os.environ.get("HAUT_OFFLINE") == "1"

    def setUp(self):
        if self.offline:
            self.skipTest("HAUT_OFFLINE=1")

    def test_slot_get_能打通(self):
        """``/slot/get`` 不需要登录，用它验签名与连通性。"""
        c = pangguai.PangguaiClient()
        r = c.call("/slot/get", {"slotKey": "android_home_newcomer_switch"})
        # 成功与否都行 —— 关键是**走到了业务层**，不是被 WAF 拦
        self.assertIsInstance(r, (Ok, Rejected))
        if isinstance(r, Rejected):
            self.assertNotIn("网页", r.message)


if __name__ == "__main__":
    unittest.main(verbosity=2)
