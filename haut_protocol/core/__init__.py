"""
核心层：HTTP、结果类型、错误归类。

这一层不认任何具体平台。胖乖、闪动、学习通都建在它上面。

## 为什么不用 requests / httpx

只用标准库（``urllib``）有两个实在的好处：

1. **装到哪儿都能跑** —— AstrBot、青龙、自己的服务器，不用先 pip install
2. **代理行为可控** —— ``build_opener(ProxyHandler({}))`` 能明确不走任何环境代理，
   而 requests 会偷偷读 ``HTTP_PROXY``。胖乖对代理 IP 段拦得比家用宽带严，
   这一条踩过一次，很疼。

## 为什么单独定义 Result

三个平台的回包形状完全不同：
- 胖乖：``{"code":0, "msg":"成功", "data":{...}}``
- 闪动：``{"code":1516, "message":"请登录后操作！"}``
- 学习通：有时 JSON，有时 HTML 重定向，有时纯文本

统一成 ``Result`` 之后，上层只关心「成功 / 要登录 / 被拒绝 / 网络失败」四件事，
不用每个调用点都去判 ``code`` 到底等于几。
"""

from .http import HttpClient, HttpError, ProxyMode
from . import trace
from .result import Result, Ok, NeedLogin, Rejected, Failed
from .errors import explain, Hint

__all__ = [
    "HttpClient",
    "HttpError",
    "ProxyMode",
    "Result",
    "Ok",
    "NeedLogin",
    "Rejected",
    "Failed",
    "explain",
    "Hint",
    "trace",
]
