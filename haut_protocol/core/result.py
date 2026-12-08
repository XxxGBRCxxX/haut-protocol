"""
统一的结果类型。

## 四种状态

| 类型 | 含义 | 上层该做什么 |
| --- | --- | --- |
| ``Ok`` | 拿到了数据 | 继续 |
| ``NeedLogin`` | 没登录 / 登录态过期 | 提示去登录 |
| ``Rejected`` | 服务器明确拒绝（参数错、额度用完…） | 把 ``message`` 给用户看 |
| ``Failed`` | 网络失败、回包不是预期的格式 | 说清是哪一种失败，别都叫「网络问题」 |

## 为什么 ``Rejected`` 和 ``Failed`` 要分开

「服务器说你今天额度用完了」和「连不上服务器」对用户是两件事：
前者重试一万次也没用，后者重试一次可能就好。
混成一个「失败了」等于什么都没说。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Generic, Optional, TypeVar

T = TypeVar("T")


class Result(Generic[T]):
    """结果基类。用 ``isinstance`` 判类型，不要用 ``ok`` 字段。"""

    __slots__ = ()

    @property
    def ok(self) -> bool:
        return isinstance(self, Ok)

    def unwrap(self) -> T:
        """取数据；不是 Ok 就抛。只在你确定成功时用。"""
        if isinstance(self, Ok):
            return self.data
        raise RuntimeError(str(self))


@dataclass
class Ok(Result[T]):
    """成功。``data`` 是解析后的业务数据。"""
    data: T

    def __str__(self) -> str:
        return "OK"


@dataclass
class NeedLogin(Result[T]):
    """没登录，或者登录态过期了。

    ``hint`` 是给用户看的一句话，说清「去做什么」而不是「哪里错了」。
    """
    hint: str = "需要先登录"

    def __str__(self) -> str:
        return "NEED_LOGIN: " + self.hint


@dataclass
class Rejected(Result[T]):
    """服务器明确拒绝了。``code`` 是它给的那个数，``message`` 是它的原话。"""
    code: int
    message: str
    raw: Any = None

    def __str__(self) -> str:
        return f"REJECTED({self.code}): {self.message}"


@dataclass
class Failed(Result[T]):
    """没走到业务层：网络断了、回包是 HTML 而不是 JSON、超时……"""
    message: str
    cause: Optional[BaseException] = None

    def __str__(self) -> str:
        return "FAILED: " + self.message


def of_code(code: Any, message: str, data: Any, ok_code: int = 0,
            login_codes: tuple = (2, 1516)) -> Result:
    """按「code + msg + data」这个常见形状造一个 Result。

    三个平台的回包都能塞进这个形状，所以这一层能共用。
    ``login_codes`` 各平台不一样，调用方传自己的。
    """
    try:
        c = int(code)
    except (TypeError, ValueError):
        return Failed("回包里的 code 不是一个数字：" + str(code)[:80])

    if c == ok_code:
        return Ok(data)
    if c in login_codes:
        return NeedLogin(message or "需要先登录")
    return Rejected(c, message or ("服务器回 code=" + str(c)), data)
