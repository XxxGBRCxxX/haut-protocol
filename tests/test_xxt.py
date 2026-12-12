"""
学习通：密码加密、签到 enc、URL 构造、活动列表解析。

加密这块**必须逐字节一致**（差一字节服务端就回「签到失败」且不说差在哪），
所以这里既验「能用同一把 key 解回来」，也验「密文长度/编码」这些一眼能看出错的形状。
"""

from __future__ import annotations

import json
import unittest
import urllib.parse

from haut_protocol.core import aes
from haut_protocol.platforms import xxt


class CryptoTest(unittest.TestCase):
    def test_密码是小写hex且能用同一把key解回(self):
        hexed = xxt.encrypt_password("114514")
        self.assertEqual(hexed, hexed.lower())
        self.assertEqual(len(hexed) % 32, 0)
        self.assertEqual(aes.ecb_decrypt(xxt.KEY, bytes.fromhex(hexed)).decode(), "114514")

    def test_同一明文永远同一密文_ECB无IV(self):
        self.assertEqual(xxt.encrypt_password("abc"), xxt.encrypt_password("abc"))

    def test_enc七字段顺序固定且能解回(self):
        hexed = xxt.enc(
            "34.83", "113.55", "123456", "43", "张三", "河南工业大学", "active-1"
        )
        plain = aes.ecb_decrypt(xxt.KEY, bytes.fromhex(hexed)).decode()
        obj = json.loads(plain)
        self.assertEqual(list(obj.keys()),
                         ["lat", "lon", "uid", "fid", "name", "address", "activeId"])
        self.assertEqual(obj["activeId"], "active-1")
        self.assertEqual(obj["name"], "张三")

    def test_enc里引号换行要转义(self):
        hexed = xxt.enc("1", "2", "u", "f", 'a"b', "c\nd", "x")
        plain = aes.ecb_decrypt(xxt.KEY, bytes.fromhex(hexed)).decode()
        self.assertIn('a\\"b', plain)
        self.assertIn("c\\nd", plain)
        self.assertNotIn("\n", plain)

    def test_fanyalogin表单(self):
        form = xxt.fanyalogin_form("13800138001", "pw")
        self.assertEqual(form["uname"], "13800138001")
        self.assertEqual(form["fid"], "-1")
        self.assertEqual(form["t"], "true")
        self.assertEqual(aes.ecb_decrypt(xxt.KEY, bytes.fromhex(form["password"])).decode(), "pw")


class UrlTest(unittest.TestCase):
    def test_活动列表URL带三个必填(self):
        url = xxt.active_list_url("c1", "k2")
        self.assertIn("/v2/apis/active/student/activelist?", url)
        q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        self.assertEqual(q["courseId"], ["c1"])
        self.assertEqual(q["classId"], ["k2"])
        self.assertEqual(q["fid"], ["0"])

    def test_预签到路径是实测那条(self):
        self.assertIn("/widget/sign/pcStuSignController/preSign?activeId=a1",
                      xxt.pre_sign_url("a1"))

    def test_签到URL带enc与位置(self):
        url = xxt.sign_url("a1", "u1", "43", "张三", "教室", "34.83", "113.55")
        q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        self.assertIn("enc", q)
        self.assertEqual(q["latitude"], ["34.83"])
        self.assertEqual(q["appType"], ["15"])

    def test_没给位置就不带经纬度(self):
        url = xxt.sign_url("a1", "u1", "43", "张三", "教室")
        q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        self.assertNotIn("latitude", q)
        self.assertNotIn("longitude", q)


class ParseTest(unittest.TestCase):
    def test_签到类型判据与App一致(self):
        for t in ("2", "42", "45", 2, 42):
            self.assertTrue(xxt.is_sign_activity(t))
        self.assertTrue(xxt.is_sign_activity("", "签到"))
        self.assertFalse(xxt.is_sign_activity("1", "作业"))

    def test_解析两种层级与三种字段名(self):
        payload = {"data": {"activeList": [
            {"id": "1", "nameOne": "签到", "activeType": "2"},
            {"activeId": "2", "name": "作业", "type": "1"},
            {"title": "没有 id 的条目"},
        ]}}
        got = xxt.parse_active_list(payload)
        self.assertEqual([x["id"] for x in got], ["1", "2"])
        self.assertTrue(got[0]["is_sign"])
        self.assertFalse(got[1]["is_sign"])

    def test_解析_平铺与list键(self):
        payload = {"list": [{"id": "9", "title": "签到啦", "type": "42"}]}
        self.assertEqual(xxt.parse_active_list(payload)[0]["id"], "9")

    def test_坏回包回空表不抛(self):
        self.assertEqual(xxt.parse_active_list(None), [])
        self.assertEqual(xxt.parse_active_list({"data": "x"}), [])

    def test_失败归类(self):
        self.assertIn("之前就签过了", xxt.explain_failure("您已签到"))
        self.assertEqual(xxt.explain_failure("没见过的原话"), "没见过的原话")


if __name__ == "__main__":
    unittest.main()
