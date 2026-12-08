"""
**纯 Python 的 AES**（2026-12-02，闪动 / 学习通 / 字段加密都要它）。

## 为什么自己写

这个包的第一条规矩是「只用标准库」——装到 AstrBot、青龙、树莓派上都不该先 ``pip install``。
标准库没有 AES（``hashlib`` 只有摘要），所以只能自己实现。

## 支持到哪

- 密钥长度 128 / 192 / 256 位；
- 模式 ECB 与 CBC（闪动用 CBC，学习通登录用 ECB）；
- 填充 PKCS#7（AES 的块是 16 字节，PKCS#7 与 PKCS#5 在这里是一回事）；
- 输出小写 hex / 原始字节 / base64 由调用方决定。

## 明确不做

- 不追求常数时间（这是协议复刻工具，不是密码库）；
- 不做 GCM/CTR（协议里没用到）；
- 不校验「填充是不是合法」到能抗 padding oracle 的程度 —— 解密只用于**读自己的密文**。

算法本身是标准 FIPS-197，`tests/test_aes.py` 里钉着 FIPS-197 与 NIST SP 800-38A 的官方向量：
**改一行实现就会红**，这是本文件唯一的质量保证。
"""

from __future__ import annotations

import base64

# ────────────────────────── 常量表 ──────────────────────────

_SBOX = (
    0x63, 0x7C, 0x77, 0x7B, 0xF2, 0x6B, 0x6F, 0xC5, 0x30, 0x01, 0x67, 0x2B, 0xFE, 0xD7, 0xAB, 0x76,
    0xCA, 0x82, 0xC9, 0x7D, 0xFA, 0x59, 0x47, 0xF0, 0xAD, 0xD4, 0xA2, 0xAF, 0x9C, 0xA4, 0x72, 0xC0,
    0xB7, 0xFD, 0x93, 0x26, 0x36, 0x3F, 0xF7, 0xCC, 0x34, 0xA5, 0xE5, 0xF1, 0x71, 0xD8, 0x31, 0x15,
    0x04, 0xC7, 0x23, 0xC3, 0x18, 0x96, 0x05, 0x9A, 0x07, 0x12, 0x80, 0xE2, 0xEB, 0x27, 0xB2, 0x75,
    0x09, 0x83, 0x2C, 0x1A, 0x1B, 0x6E, 0x5A, 0xA0, 0x52, 0x3B, 0xD6, 0xB3, 0x29, 0xE3, 0x2F, 0x84,
    0x53, 0xD1, 0x00, 0xED, 0x20, 0xFC, 0xB1, 0x5B, 0x6A, 0xCB, 0xBE, 0x39, 0x4A, 0x4C, 0x58, 0xCF,
    0xD0, 0xEF, 0xAA, 0xFB, 0x43, 0x4D, 0x33, 0x85, 0x45, 0xF9, 0x02, 0x7F, 0x50, 0x3C, 0x9F, 0xA8,
    0x51, 0xA3, 0x40, 0x8F, 0x92, 0x9D, 0x38, 0xF5, 0xBC, 0xB6, 0xDA, 0x21, 0x10, 0xFF, 0xF3, 0xD2,
    0xCD, 0x0C, 0x13, 0xEC, 0x5F, 0x97, 0x44, 0x17, 0xC4, 0xA7, 0x7E, 0x3D, 0x64, 0x5D, 0x19, 0x73,
    0x60, 0x81, 0x4F, 0xDC, 0x22, 0x2A, 0x90, 0x88, 0x46, 0xEE, 0xB8, 0x14, 0xDE, 0x5E, 0x0B, 0xDB,
    0xE0, 0x32, 0x3A, 0x0A, 0x49, 0x06, 0x24, 0x5C, 0xC2, 0xD3, 0xAC, 0x62, 0x91, 0x95, 0xE4, 0x79,
    0xE7, 0xC8, 0x37, 0x6D, 0x8D, 0xD5, 0x4E, 0xA9, 0x6C, 0x56, 0xF4, 0xEA, 0x65, 0x7A, 0xAE, 0x08,
    0xBA, 0x78, 0x25, 0x2E, 0x1C, 0xA6, 0xB4, 0xC6, 0xE8, 0xDD, 0x74, 0x1F, 0x4B, 0xBD, 0x8B, 0x8A,
    0x70, 0x3E, 0xB5, 0x66, 0x48, 0x03, 0xF6, 0x0E, 0x61, 0x35, 0x57, 0xB9, 0x86, 0xC1, 0x1D, 0x9E,
    0xE1, 0xF8, 0x98, 0x11, 0x69, 0xD9, 0x8E, 0x94, 0x9B, 0x1E, 0x87, 0xE9, 0xCE, 0x55, 0x28, 0xDF,
    0x8C, 0xA1, 0x89, 0x0D, 0xBF, 0xE6, 0x42, 0x68, 0x41, 0x99, 0x2D, 0x0F, 0xB0, 0x54, 0xBB, 0x16,
)

_INV_SBOX = [0] * 256
for _i, _v in enumerate(_SBOX):
    _INV_SBOX[_v] = _i

_RCON = (0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36, 0x6C, 0xD8, 0xAB, 0x4D)


def _xtime(a: int) -> int:
    a <<= 1
    if a & 0x100:
        a = (a ^ 0x1B) & 0xFF
    return a


def _mul(a: int, b: int) -> int:
    """GF(2^8) 乘法（只用到 1/2/3/9/11/13/14）。"""
    out = 0
    for _ in range(8):
        if b & 1:
            out ^= a
        b >>= 1
        a = _xtime(a)
    return out & 0xFF


class AES:
    """一个 AES 实例（密钥已展开）。同一把 key 复用它比每次 new 快得多。"""

    def __init__(self, key: bytes):
        if len(key) not in (16, 24, 32):
            raise ValueError("AES 的密钥只能是 16 / 24 / 32 字节（现在是 %d）" % len(key))
        self.key = bytes(key)
        self.rounds = {16: 10, 24: 12, 32: 14}[len(key)]
        self.round_keys = self._expand(self.key)

    # ── 密钥扩展 ──
    def _expand(self, key: bytes) -> list[list[int]]:
        nk = len(key) // 4
        total = 4 * (self.rounds + 1)
        w = [list(key[4 * i:4 * i + 4]) for i in range(nk)]
        for i in range(nk, total):
            temp = list(w[i - 1])
            if i % nk == 0:
                temp = temp[1:] + temp[:1]
                temp = [_SBOX[b] for b in temp]
                temp[0] ^= _RCON[i // nk - 1]
            elif nk > 6 and i % nk == 4:
                temp = [_SBOX[b] for b in temp]
            w.append([w[i - nk][j] ^ temp[j] for j in range(4)])
        # 每轮 16 字节
        return [sum(w[4 * r:4 * r + 4], []) for r in range(self.rounds + 1)]

    # ── 单块 ──
    def encrypt_block(self, block: bytes) -> bytes:
        if len(block) != 16:
            raise ValueError("AES 块必须是 16 字节")
        s = [block[i] ^ self.round_keys[0][i] for i in range(16)]
        for r in range(1, self.rounds + 1):
            s = [_SBOX[b] for b in s]
            s = self._shift_rows(s)
            if r != self.rounds:
                s = self._mix_columns(s)
            s = [s[i] ^ self.round_keys[r][i] for i in range(16)]
        return bytes(s)

    def decrypt_block(self, block: bytes) -> bytes:
        if len(block) != 16:
            raise ValueError("AES 块必须是 16 字节")
        s = [block[i] ^ self.round_keys[self.rounds][i] for i in range(16)]
        for r in range(self.rounds - 1, -1, -1):
            s = self._inv_shift_rows(s)
            s = [_INV_SBOX[b] for b in s]
            s = [s[i] ^ self.round_keys[r][i] for i in range(16)]
            if r != 0:
                s = self._inv_mix_columns(s)
        return bytes(s)

    @staticmethod
    def _shift_rows(s: list[int]) -> list[int]:
        # 状态按列存：s[c*4 + r]
        return [
            s[0], s[5], s[10], s[15],
            s[4], s[9], s[14], s[3],
            s[8], s[13], s[2], s[7],
            s[12], s[1], s[6], s[11],
        ]

    @staticmethod
    def _inv_shift_rows(s: list[int]) -> list[int]:
        return [
            s[0], s[13], s[10], s[7],
            s[4], s[1], s[14], s[11],
            s[8], s[5], s[2], s[15],
            s[12], s[9], s[6], s[3],
        ]

    @staticmethod
    def _mix_columns(s: list[int]) -> list[int]:
        out = [0] * 16
        for c in range(4):
            a0, a1, a2, a3 = s[4 * c:4 * c + 4]
            out[4 * c + 0] = _mul(a0, 2) ^ _mul(a1, 3) ^ a2 ^ a3
            out[4 * c + 1] = a0 ^ _mul(a1, 2) ^ _mul(a2, 3) ^ a3
            out[4 * c + 2] = a0 ^ a1 ^ _mul(a2, 2) ^ _mul(a3, 3)
            out[4 * c + 3] = _mul(a0, 3) ^ a1 ^ a2 ^ _mul(a3, 2)
        return out

    @staticmethod
    def _inv_mix_columns(s: list[int]) -> list[int]:
        out = [0] * 16
        for c in range(4):
            a0, a1, a2, a3 = s[4 * c:4 * c + 4]
            out[4 * c + 0] = _mul(a0, 14) ^ _mul(a1, 11) ^ _mul(a2, 13) ^ _mul(a3, 9)
            out[4 * c + 1] = _mul(a0, 9) ^ _mul(a1, 14) ^ _mul(a2, 11) ^ _mul(a3, 13)
            out[4 * c + 2] = _mul(a0, 13) ^ _mul(a1, 9) ^ _mul(a2, 14) ^ _mul(a3, 11)
            out[4 * c + 3] = _mul(a0, 11) ^ _mul(a1, 13) ^ _mul(a2, 9) ^ _mul(a3, 14)
        return out


# ────────────────────────── 填充 ──────────────────────────

def pkcs7_pad(data: bytes, block: int = 16) -> bytes:
    n = block - (len(data) % block)
    return data + bytes([n]) * n


def pkcs7_unpad(data: bytes, block: int = 16) -> bytes:
    if not data or len(data) % block:
        raise ValueError("密文长度不是块大小的整数倍")
    n = data[-1]
    if n < 1 or n > block or data[-n:] != bytes([n]) * n:
        raise ValueError("填充不合法（不是 PKCS#7，或者密钥不对）")
    return data[:-n]


# ────────────────────────── 模式 ──────────────────────────

def _blocks(data: bytes) -> list[bytes]:
    if len(data) % 16:
        raise ValueError("数据长度必须是 16 的整数倍（先用 pkcs7_pad）")
    return [data[i:i + 16] for i in range(0, len(data), 16)]


def ecb_encrypt(key: bytes, data: bytes, pad: bool = True) -> bytes:
    aes = AES(key)
    raw = pkcs7_pad(data) if pad else data
    return b"".join(aes.encrypt_block(b) for b in _blocks(raw))


def ecb_decrypt(key: bytes, data: bytes, unpad: bool = True) -> bytes:
    aes = AES(key)
    out = b"".join(aes.decrypt_block(b) for b in _blocks(data))
    return pkcs7_unpad(out) if unpad else out


def cbc_encrypt(key: bytes, iv: bytes, data: bytes, pad: bool = True) -> bytes:
    if len(iv) != 16:
        raise ValueError("CBC 的 IV 必须是 16 字节")
    aes = AES(key)
    raw = pkcs7_pad(data) if pad else data
    prev = bytes(iv)
    out = bytearray()
    for b in _blocks(raw):
        block = bytes(x ^ y for x, y in zip(b, prev))
        prev = aes.encrypt_block(block)
        out += prev
    return bytes(out)


def cbc_decrypt(key: bytes, iv: bytes, data: bytes, unpad: bool = True) -> bytes:
    if len(iv) != 16:
        raise ValueError("CBC 的 IV 必须是 16 字节")
    aes = AES(key)
    prev = bytes(iv)
    out = bytearray()
    for b in _blocks(data):
        plain = bytes(x ^ y for x, y in zip(aes.decrypt_block(b), prev))
        out += plain
        prev = b
    return pkcs7_unpad(bytes(out)) if unpad else bytes(out)


# ────────────────────────── 便捷函数（协议里用得多）──────────────────────────

def ecb_hex(key: bytes, text: str) -> str:
    """AES/ECB/PKCS7 → 小写 hex（学习通登录密码、签到 enc 都是这个）。"""
    return ecb_encrypt(key, text.encode("utf-8")).hex()


def cbc_b64(key: bytes, iv: bytes, text: str) -> str:
    """AES/CBC/PKCS7 → base64（闪动的 sign 与字段加密都是这个）。"""
    return base64.b64encode(cbc_encrypt(key, iv, text.encode("utf-8"))).decode("ascii")


def b64_cbc_decrypt_text(key: bytes, iv: bytes, b64: str) -> str:
    """字段加密的反向：base64 → 明文（失败抛 ValueError，调用方自己决定怎么报）。"""
    return cbc_decrypt(key, iv, base64.b64decode(b64)).decode("utf-8", "replace")
