"""
闪动校园：签名 / 字段加密 / 滑块 / 请求体。

**向量来源说明**：下面几条固定输出（sign / field / point）先用 07 项目的 JS 实现
（``07-shandong-run/lib/crypto.js``，8.7.7 profile）在同一台机器上算出来，再用本模块算一遍，
两边逐字相同才写进这里。也就是说它们不是「本实现的自我快照」，而是**两套独立实现的交叉验证**。
"""

from __future__ import annotations

import json
import unittest

from haut_protocol.core.http import Response
from haut_protocol.core.result import NeedLogin, Ok, Rejected
from haut_protocol.platforms import shandong as sd

BODY_877 = (
    '{"appVersion":"8.7.7","buildVersion":"26101017","appCode":"SD001",'
    '"deviceId":"0011223344556677","platform":"2","modelName":"Xiaomi 14",'
    '"systemVersion":"14","channel":"xiaomi","timestamp":"1700000000000"}'
)


class SignTest(unittest.TestCase):
    def test_swap8(self):
        hex64 = "0123456789abcdef" * 4
        self.assertEqual(sd.swap8(hex64),
                         "89abcdef89abcdef0123456789abcdef0123456789abcdef0123456701234567")
        with self.assertRaises(ValueError):
            sd.swap8("abc")

    def test_与JS实现交叉验证的签名(self):
        expect = ("mnIRuVweV7my3qhHPUsT0JK2Nckhae3ZspqYaGd0W8q/qvNpWdlaH+rBnYSWSxY+"
                  "YuL0RG7SOBxeE1mow3KnxQIrudbIyi44UuBSJp01k0U=")
        self.assertEqual(sd.sign(BODY_877, sd.SIGN_SEED_877), expect)

    def test_不同种子出不同签名(self):
        a = sd.sign(BODY_877, sd.SIGN_SEED_877)
        b = sd.sign(BODY_877, sd.SIGN_SEED)
        self.assertNotEqual(a, b)
        # 当前基线（env9）与 env10 也是两把
        self.assertNotEqual(sd.sign(BODY_877, sd.SIGN_SEED), sd.sign(BODY_877, sd.SIGN_SEED_ENV10))

    def test_签名字节变一个就变(self):
        base = sd.sign("{}")
        self.assertNotEqual(base, sd.sign("{} "))
        self.assertNotEqual(base, sd.sign('{"a":1}'))

    def test_密钥补齐到32字节(self):
        self.assertEqual(len(sd.sign_key()), 32)
        self.assertEqual(sd.sign_key()[:16], b"Z3MDTC9JATA1SSYB")


class FieldAndPointTest(unittest.TestCase):
    def test_字段加密与JS一致且能解回(self):
        expect = "WQZsdeHd/SBQZ8ZhmJzWhg=="
        self.assertEqual(sd.encrypt_field("13800138000"), expect)
        self.assertEqual(sd.decrypt_field(expect), "13800138000")

    def test_滑块明文按浮点输出(self):
        self.assertEqual(sd.point_json(100), '{"x":109.5,"y":15.0}')
        self.assertEqual(sd.point_json(50.2), '{"x":59.5,"y":15.0}')
        with self.assertRaises(ValueError):
            sd.decrypt_field("not-base64")

    def test_滑块密文与JS一致(self):
        self.assertEqual(sd.point_cipher(100), "Pi7+mNkvRxbLi5qpIoackRhyuIaquPawFcnm/qXR3Qc=")

    def test_先减再取整的顺序不能换(self):
        # trunc(x-6.5)+16.5：x=10.2 → trunc(3.7)=3 → 19.5；若先取整再加会得到 20.5
        self.assertIn('"x":19.5', sd.point_json(10.2))


class BodyTest(unittest.TestCase):
    def test_公共参数里时间戳是字符串(self):
        b = sd.common_body("0011223344556677", ts_ms=1700000000000)
        self.assertEqual(b["timestamp"], "1700000000000")
        self.assertEqual(b["appCode"], "SD001")
        self.assertEqual(b["platform"], "2")

    def test_登录体把手机号与密码都加密(self):
        raw = sd.login_password_body("13800138000", "114514", '{"x":109.5,"y":15.0}',
                                     "0011223344556677", ts_ms=1)
        obj = json.loads(raw)
        self.assertNotIn("13800138000", raw)
        self.assertNotIn("114514", raw)
        self.assertEqual(sd.decrypt_field(obj["loginName"]), "13800138000")
        self.assertEqual(sd.decrypt_field(obj["password"]), "114514")
        self.assertEqual(obj["captchaPoint"], '{"x":109.5,"y":15.0}')

    def test_紧凑JSON没有空格(self):
        raw = sd.login_check_body("13800138000", "d", ts_ms=1)
        self.assertNotIn(": ", raw)
        self.assertNotIn(", ", raw)

    def test_请求头_POST有sign_GET没有(self):
        h = sd.headers_for("{}", token="t", satoken="s", path="/run/checkSunRunConfig")
        self.assertIn("sign", h)
        self.assertEqual(h["api"], "run")
        self.assertEqual(h["v"], "checkSunRunConfig")
        self.assertEqual(h["satoken"], "s")
        g = sd.headers_for(None, token="t")
        self.assertNotIn("sign", g)
        self.assertEqual(g["Authorization"], "t")


class FakeHttp:
    def __init__(self, status=200, body=""):
        self.status = status
        self.body = body
        self.calls = []

    def post_json(self, url, payload, headers=None):
        self.calls.append(("POST", url, payload, headers))
        return Response(self.status, self.body, {})

    def get(self, url, headers=None):
        self.calls.append(("GET", url, None, headers))
        return Response(self.status, self.body, {})


class ClientParseTest(unittest.TestCase):
    def test_成功回包取data(self):
        c = sd.Client(http=FakeHttp(body='{"code":0,"data":{"ok":1}}'))
        r = c.sun_rule()
        self.assertIsInstance(r, Ok)
        self.assertEqual(r.data, {"ok": 1})

    def test_1516是登录失效(self):
        c = sd.Client(http=FakeHttp(body='{"code":1516,"message":"请登录后操作！"}'))
        self.assertIsInstance(c.sun_rule(), NeedLogin)

    def test_已知码给人话并保留原文(self):
        c = sd.Client(http=FakeHttp(body='{"code":1006,"message":"您的手速太快了"}'))
        r = c.sun_rule()
        self.assertIsInstance(r, Rejected)
        self.assertIn("1.4", r.message)
        self.assertIn("您的手速太快了", r.message)

    def test_认不出的码照抄原文(self):
        c = sd.Client(http=FakeHttp(body='{"code":9999,"message":"没见过的话"}'))
        r = c.sun_rule()
        self.assertIsInstance(r, Rejected)
        self.assertIn("没见过的话", r.message)

    def test_回HTML说明是WAF(self):
        c = sd.Client(http=FakeHttp(status=200, body="<html>waf拦截</html>"))
        r = c.sun_rule()
        self.assertIn("WAF", r.message)

    def test_没有token时校验会话直接说没登录(self):
        c = sd.Client(http=FakeHttp())
        self.assertIsInstance(c.validate_session(), NeedLogin)


if __name__ == "__main__":
    unittest.main()
