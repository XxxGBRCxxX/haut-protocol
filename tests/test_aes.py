"""
AES 实现的**官方向量**测试（FIPS-197 / NIST SP 800-38A）。

这三个向量是判断「自己写的 AES 到底对不对」的唯一硬证据：
改一行实现、少一轮、S 盒抄错一个字节，这里立刻红。
"""

from __future__ import annotations

import unittest

from haut_protocol.core import aes


def h(s: str) -> bytes:
    return bytes.fromhex(s.replace(" ", ""))


class AesBlockTest(unittest.TestCase):
    def test_fips197_aes128(self):
        key = h("000102030405060708090a0b0c0d0e0f")
        plain = h("00112233445566778899aabbccddeeff")
        expect = h("69c4e0d86a7b0430d8cdb78070b4c55a")
        self.assertEqual(aes.AES(key).encrypt_block(plain), expect)
        self.assertEqual(aes.AES(key).decrypt_block(expect), plain)

    def test_fips197_aes192(self):
        key = h("000102030405060708090a0b0c0d0e0f1011121314151617")
        plain = h("00112233445566778899aabbccddeeff")
        expect = h("dda97ca4864cdfe06eaf70a0ec0d7191")
        self.assertEqual(aes.AES(key).encrypt_block(plain), expect)

    def test_fips197_aes256(self):
        key = h("000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f")
        plain = h("00112233445566778899aabbccddeeff")
        expect = h("8ea2b7ca516745bfeafc49904b496089")
        self.assertEqual(aes.AES(key).encrypt_block(plain), expect)
        self.assertEqual(aes.AES(key).decrypt_block(expect), plain)

    def test_密钥长度不对要报错(self):
        for bad in (b"short", b"x" * 20, b"y" * 33):
            with self.assertRaises(ValueError):
                aes.AES(bad)


class ModeTest(unittest.TestCase):
    def test_nist_cbc_aes128_第一块(self):
        # NIST SP 800-38A F.2.1
        key = h("2b7e151628aed2a6abf7158809cf4f3c")
        iv = h("000102030405060708090a0b0c0d0e0f")
        plain = h("6bc1bee22e409f96e93d7e117393172a")
        expect = h("7649abac8119b246cee98e9b12e9197d")
        self.assertEqual(aes.cbc_encrypt(key, iv, plain, pad=False), expect)
        self.assertEqual(aes.cbc_decrypt(key, iv, expect, unpad=False), plain)

    def test_ecb往返与填充(self):
        key = b"u2oh6Vu^HWe4_AES"
        for text in ("", "a", "1234567890123456", "密码带中文"):
            raw = aes.ecb_encrypt(key, text.encode("utf-8"))
            self.assertEqual(len(raw) % 16, 0)
            self.assertEqual(aes.ecb_decrypt(key, raw), text.encode("utf-8"))

    def test_ecb_hex是小写且解开等于原文(self):
        key = b"u2oh6Vu^HWe4_AES"
        hexed = aes.ecb_hex(key, "114514")
        self.assertEqual(hexed, hexed.lower())
        self.assertEqual(len(hexed) % 32, 0)
        self.assertEqual(aes.ecb_decrypt(key, h(hexed)).decode(), "114514")

    def test_cbc的iv长度不对要报错(self):
        with self.assertRaises(ValueError):
            aes.cbc_encrypt(b"k" * 32, b"short-iv", b"x")

    def test_坏填充要抛(self):
        with self.assertRaises(ValueError):
            aes.pkcs7_unpad(b"\x00" * 15 + b"\x05")

    def test_填充满块(self):
        self.assertEqual(len(aes.pkcs7_pad(b"a" * 16)), 32)
        self.assertEqual(aes.pkcs7_unpad(aes.pkcs7_pad(b"a" * 16)), b"a" * 16)


if __name__ == "__main__":
    unittest.main()
