"""
haut-protocol —— 河南工业大学校园相关平台的协议实现。

自己写的一份，不依赖任何第三方 SDK 或他人的协议库。

## 装

不需要安装，把目录放到 ``sys.path`` 里就行::

    import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from haut_protocol.platforms import pangguai

    c = pangguai.PangguaiClient()
    r = c.send_code("13800138000")
    if r.ok:
        print("发出去了")

## 已实现

| 平台 | 模块 | 状态 |
| --- | --- | --- |
| 胖乖生活 | ``platforms.pangguai`` | 发码 / 登录 / 查店铺 / 查设备 **已验证** |
| 闪动校园 | （待写） | 签名已验通，提交未验 |
| 学习通 | （待写） | 登录已验通，签到未验 |

## 设计上的三条规矩

1. **只用标准库**。装到哪儿都能跑，不用先 pip install。
2. **错误分四种**：成功 / 要登录 / 被拒绝 / 网络失败。见 ``core.result``。
3. **认不出就照抄原文**。绝不编一个「网络不好」糊弄过去。
"""

from . import core, platforms

__version__ = "0.1.0"

__all__ = ["core", "platforms"]
