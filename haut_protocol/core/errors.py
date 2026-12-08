"""
错误归类：把服务器的原话翻成用户能照着做的事。

## 为什么要这一层

服务器回「今日获取验证码已达上限」，用户看到只会做一件事：**再点一次**。
连点十次、等一晚上，第二天还是不知道该怎么办。

归类之后同一句话变成：

    今天这个号要验证码的次数用完了，明天再试。重试、换网络都没用。

**认不出的一律照抄原文**，不猜、不编一个「网络不好」。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional


@dataclass
class Hint:
    """一条归类规则。"""

    #: 命中这个子串就归到这条
    keyword: str
    #: 给用户看的下一步动作
    advice: str

    def render(self, raw: str) -> str:
        """拼成「建议 + 原文」的样子。原文一定带上，方便用户或开发者对账。"""
        return self.advice + "\n（服务器原话：「" + raw.strip() + "」）"


#: 胖乖的发码失败归类。**顺序有意义** —— 先匹配具体的。
PANGGUAI_SEND_CODE: tuple[Hint, ...] = (
    Hint("今日获取验证码已达上限",
         "今天这个号要验证码的次数用完了，明天再试。重试、换网络都没用。"),
    Hint("获取太频繁", "发得太快了，等 60 秒再发。"),
    Hint("已达上限", "今天的额度用完了，明天再试。"),
    Hint("未注册", "这个号还没注册过胖乖。"),
    Hint("号码格式", "手机号看着不对，核对一下。"),
    Hint("欠费", "这个号码可能欠费停机，收不到短信。"),
)

#: 胖乖的登录失败归类。
PANGGUAI_LOGIN: tuple[Hint, ...] = (
    Hint("验证码错误", "验证码不对。看一下短信，别把上一轮的码填进来。"),
    Hint("验证码已过期", "验证码过期了，重新获取一个。"),
    Hint("验证码失效", "验证码过期了，重新获取一个。"),
    Hint("未注册", "这个号还没注册过胖乖。"),
    Hint("冻结", "这个号被冻结了，得走官方客服。"),
)

#: 闪动的失败归类。
SHANDONG: tuple[Hint, ...] = (
    Hint("请登录后操作", "登录态过期了，重新登录一次。"),
    Hint("签名", "签名算法可能跟着版本变了，得重新抓包。"),
    Hint("验证码", "要过滑块人机验证。"),
    Hint("频繁", "操作太频繁，等一会儿。"),
)

#: 学习通的失败归类。
CHAOXING: tuple[Hint, ...] = (
    Hint("请先登录", "登录态过期了，重新登录一次。"),
    Hint("未登录", "登录态过期了，重新登录一次。"),
    Hint("已签到", "这次之前就签过了。"),
    Hint("活动已结束", "这次签到已经结束了，签不上。"),
)


def explain(raw: str, rules: Iterable[Hint]) -> str:
    """按 ``rules`` 归类。认不出就原样返回 ``raw``（去掉首尾空白）。"""
    t = (raw or "").strip()
    if not t:
        return ""
    for h in rules:
        if h.keyword in t:
            return h.render(t)
    return t


def best_match(raw: str, rules: Iterable[Hint]) -> Optional[Hint]:
    """只取命中的那条规则，不要拼好的文本。需要自己排版时用。"""
    t = (raw or "").strip()
    for h in rules:
        if h.keyword in t:
            return h
    return None
