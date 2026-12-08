"""
完美校园：URL 构造与三层回包解析。

这个平台的坑全在「怎么判成功」：外层 `code_=0` 对不存在的学号也成立，
所以测试重点放在**里层 body** 与 **不拿 0 冒充读数**。
"""

from __future__ import annotations

import json
import unittest
import urllib.parse

from haut_protocol.core.http import Response
from haut_protocol.core.result import Failed, Ok, Rejected
from haut_protocol.platforms import wanxiao


def q_of(url: str) -> dict:
    return urllib.parse.parse_qs(urllib.parse.urlparse(url).query, keep_blank_values=True)


class UrlTest(unittest.TestCase):
    def test_房间列表URL参数齐(self):
        url = wanxiao.rooms_url("2023123456")
        self.assertTrue(url.startswith(wanxiao.BASE + "?"))
        q = q_of(url)
        self.assertEqual(q["customercode"], ["43"])
        self.assertEqual(q["method"], ["getbindroom"])
        param = json.loads(q["param"][0])
        self.assertEqual(param["cmd"], "getbindroom")
        self.assertEqual(param["account"], "2023123456")

    def test_详情URL带command与时间戳(self):
        url = wanxiao.detail_url("2023123456", "12345", ts=1700000000000)
        q = q_of(url)
        self.assertEqual(q["command"], ["JBSWaterElecService"])
        param = json.loads(q["param"][0])
        self.assertEqual(param["roomverify"], "12345")
        self.assertEqual(param["timestamp"], "1700000000000")

    def test_roomverify必须是数字(self):
        with self.assertRaises(ValueError):
            wanxiao.detail_url("2023123456", "probe")


class EnvelopeTest(unittest.TestCase):
    def test_剥三层(self):
        outer = {"code_": 0, "result_": "true",
                 "body": json.dumps({"result": "0", "roomlist": []}, ensure_ascii=False),
                 "message_": "获取成功！"}
        r = wanxiao.parse_envelope(json.dumps(outer, ensure_ascii=False))
        self.assertIsInstance(r, Ok)
        self.assertEqual(r.data["result"], "0")

    def test_外层非0按失败(self):
        r = wanxiao.parse_envelope('{"code_": 500, "message_": "服务器忙"}')
        self.assertIsInstance(r, Rejected)
        self.assertIn("服务器忙", r.message)

    def test_body不是JSON要说清(self):
        r = wanxiao.parse_envelope('{"code_":0,"body":"<html>x</html>"}')
        self.assertIsInstance(r, Failed)
        self.assertIn("body 不是 JSON", r.message)

    def test_回HTML是网关拦了(self):
        r = wanxiao.parse_envelope("<html>waf</html>")
        self.assertIsInstance(r, Failed)
        self.assertIn("不是 JSON", r.message)


class ParseBodyTest(unittest.TestCase):
    def test_房间列表只收数字roomverify(self):
        inner = {"roomlist": [
            {"roomverify": "12345", "roomname": "3号楼 502"},
            {"roomverify": "abc", "roomname": "坏条目"},
            {"roomid": "6789"},
        ]}
        got = wanxiao.rooms_of(inner)
        self.assertEqual([x["roomverify"] for x in got], ["12345", "6789"])
        self.assertEqual(got[0]["name"], "3号楼 502")

    def test_房间列表认data字典形态(self):
        inner = {"data": {"list": [{"roomverify": "1", "room": "A"}]}}
        self.assertEqual(wanxiao.rooms_of(inner)[0]["name"], "A")

    def test_空房间列表回空表(self):
        self.assertEqual(wanxiao.rooms_of({"result": "0", "existflag": "0"}), [])

    def test_读数字段取认得出的(self):
        inner = {"result": "0", "sudong": "12.30", "useElec": "3.2", "roomName": "3-502"}
        got = wanxiao.readings_of(inner)
        self.assertEqual(got["sudong"], "12.30")
        self.assertEqual(got["useElec"], "3.2")
        self.assertEqual(got["roomName"], "3-502")

    def test_里层result非0要带原话(self):
        inner = {"result": "-1000213", "message": "接收数据异常"}
        got = wanxiao.readings_of(inner)
        self.assertIn("error", got)
        self.assertIn("接收数据异常", got["error"])

    def test_读数藏在json字符串里也能取(self):
        inner = {"result": "0", "data": json.dumps({"elec": "5.5"})}
        self.assertEqual(wanxiao.readings_of(inner)["elec"], "5.5")

    def test_认不出字段回空(self):
        self.assertEqual(wanxiao.readings_of({"result": "0"}), {})


class FakeHttp:
    def __init__(self, body="", status=200):
        self.body = body
        self.status = status
        self.urls = []

    def post_form(self, url, form, headers=None):
        self.urls.append(url)
        return Response(self.status, self.body, {})


class ClientTest(unittest.TestCase):
    def test_rooms包出房间(self):
        outer = {"code_": 0, "body": json.dumps({"roomlist": [{"roomverify": "1", "roomname": "A"}]})}
        c = wanxiao.Client(http=FakeHttp(json.dumps(outer)))
        r = c.rooms("2023123456")
        self.assertIsInstance(r, Ok)
        self.assertEqual(r.data[0]["roomverify"], "1")

    def test_学号空直接拒(self):
        c = wanxiao.Client(http=FakeHttp())
        self.assertIsInstance(c.rooms("  "), Rejected)

    def test_详情读数(self):
        outer = {"code_": 0, "body": json.dumps({"result": "0", "sudong": "9.9"})}
        c = wanxiao.Client(http=FakeHttp(json.dumps(outer)))
        r = c.detail("2023123456", "123")
        self.assertIsInstance(r, Ok)
        self.assertEqual(r.data["sudong"], "9.9")

    def test_详情坏roomverify被拒(self):
        c = wanxiao.Client(http=FakeHttp())
        self.assertIsInstance(c.detail("2023123456", "probe"), Rejected)


if __name__ == "__main__":
    unittest.main()
