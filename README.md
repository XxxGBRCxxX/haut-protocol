# 全平台协议文档库

> 校园平台协议的自写实现与文档库

![platform](https://img.shields.io/badge/platform-Windows-0ea5e9) ![platform](https://img.shields.io/badge/platform-Linux-64748b) ![stack](https://img.shields.io/badge/stack-Python-94a3b8) ![stack](https://img.shields.io/badge/stack-JavaScript-94a3b8) ![stack](https://img.shields.io/badge/stack-Node.js-94a3b8)

## 简介

把胖乖生活、学习通、闪动校园、完美校园四个平台从真机流量里逆出来的协议收成一份纯标准库的 Python 包：统一四种结果状态、可关代理的 HTTP 层、请求追踪与自写 AES，再包一层零依赖 REST 服务给 App 和 QQ bot 调；旁边还整理了一份 38 篇的协议文档库，覆盖十个平台的接口、错误码与抓包复现。

**要点**

- 同一套协议只留一份实现，bot、App 与服务都调它
- 香港机房调不通就加 relay，让国内机器替它出网
- 开锁只确认路径存在，没真开过——不拿别人的机器试
- 认不出的错误照抄原文，绝不编一句「网络不好」糊弄

## 功能（共 22 项）

### 协议实现（6）

- **胖乖生活客户端** — 表单体提交、okhttp/3.14.9 的 UA、验证码走 verify 参数；发码、登录、附近店铺、店铺设备与最近设备五条链路，路径都对着实机流量核过。
- **闪动校园签名** — sign 用 AES-256-CBC 再 swap8，种子串补零到 32 字节；字段加密与滑块 pointJson 用另外两把密钥，混用的表现是 1604 密码不正确。
- **闪动登录与只读查询** — 四步登录、会话校验、阳光跑规则与记录列表真发请求；请求体构造离线可预览，提交跑步记录明确不做，留给别处编排。
- **完美校园水电查询** — 不登录只要学号，customercode 必须小写 43；回包三层嵌套，判成功要看 body 里有没有房间，外层 code_ 为 0 不代表查到东西。
- **学习通加密构件** — 登录密码与签到 enc 共用一把 AES-128-ECB 密钥，PKCS#7 填充后输出小写 hex；七字段顺序固定，差一个字节就是签到失败。
- **学习通活动解析** — 活动列表回包解析与签到类型判定，与 App 端 XxtSignList.isSign 同一口径；只给构造与解析，不代点签到、也不带账号。

### 核心层（5）

- **标准库 HTTP 层** — 基于 urllib 自建，默认 ProxyMode.NONE，环境里的 HTTP_PROXY 一律不读；传输失败统一抛 HttpError，把状态码与回包正文一起带出来。
- **四态结果类型** — Ok、NeedLogin、Rejected、Failed 四个类，用 isinstance 判而不是看 ok 字段；成功给 unwrap，其余把 message 与原文一起带出来。
- **错误归类** — Hint 按关键词给下一步建议，规则从具体排到宽泛；每条都附服务器原话，认不出就整句照抄，不编一句网络不好糊弄过去。
- **请求追踪** — 在内存里按环形记录每次出网的 URL、头、body、耗时与回包；token 只留前后四位、手机号打码，条数封顶且不落盘。
- **纯 Python AES** — 自实现 FIPS-197：128/192/256 位密钥、ECB 与 CBC、PKCS#7 填充；单测钉着 NIST SP 800-38A 官方向量，改一行实现就会红。

### 服务与中转（3）

- **零依赖 REST 服务** — http.server 包出健康探针与胖乖五个端点，除探针外都要 X-API-Key；四种结果分别映射 200、400、401、502，冷却回 429。
- **国内中转（Python）** — relay_server、relay_v2、relay_win 三份：国内机器把 /proxy/ 后的原路径原样转发并带回回包，分别适配 Linux 与 Windows 常驻。
- **Node 中转** — relay.js 零 npm 依赖，只用内置 http、https、crypto；起因是服务器上的 Python 3.8 不认 dataclass(slots=True)。

### 测试与验证（3）

- **100 条单测** — test_core 39 条、shandong 19、wanxiao 18、xxt 14、aes 10，共 100 条；常量、错误归类、参数校验与加解密固定向量都钉住。
- **原始请求探针** — raw_probe.py 完全绕开 haut_protocol，直接用 urllib 打一条请求，把每个头与 body 逐字节摊开，用来证明请求不是自己发明的一套。
- **离线可跑** — HAUT_OFFLINE=1 只跑不联网的用例；联网那几条验的是业务层能过 WAF，而不是被兜底页挡住，两种结果分开看。

### 协议文档库（5）

- **四套子文档** — docs 下 38 篇：按平台写的散稿 01 到 10、全平台整合版八平台加错误码与附录、面向机器人插件的插件协议、狐友单平台深挖的 v2 十篇。
- **验证标记** — 每篇标已实测、代码在用未复测、待抓包三档；待抓包的条目只是线索不是结论，照抄有风险，这个区分写在每份文档开头。
- **平台索引与口径冲突** — 总入口按平台列包名、域名、覆盖项目与验证程度，并登记三处已知口径冲突，读之前先知道哪一份更可信、该以谁为准。
- **跨平台错误码** — 狐友、B 站、教务的常见状态码与处置方式收在一篇，配风控说明，避免把对面拒绝当成连不上、让用户白重试一晚上。
- **抓包附录** — Charles 与 mitmproxy 的抓包环境、Android 7 以上证书要装进系统信任区或用可调试包、签名怎么复现、以及踩过的常见坑。

## 技术栈

`Python` `JavaScript` `Node.js`

## 快速开始

**环境**

Python 3.8+（核心零第三方依赖）；中转脚本用 Node.js。

**跑测试**

```
python -m pytest tests -q
# 或逐份：python tests/test_aes.py
```

**起服务**

```
python api_server.py      # 本机 REST 服务
python relay_server.py    # 境外 IP 中转
```

**协议文档**

每个平台的抓包结论在 `docs/协议文档/`，写明哪些验证过、哪些没验。

**抓包**

`raw_probe.py` 是裸探针，用来对着真机流量复核参数。

## 协议文档

- [胖乖生活协议（com.qiekj.user 1.143.1）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/01-%E8%83%96%E4%B9%96%E7%94%9F%E6%B4%BB%E5%8D%8F%E8%AE%AE.md)
- [学习通协议（com.chaoxing.mobile 7.0.4）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/02-%E5%AD%A6%E4%B9%A0%E9%80%9A%E5%8D%8F%E8%AE%AE.md)
- [闪动校园协议（com.huachenjie.shandong_school_pro / 8.7.9 与 2.0.9）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/03-%E9%97%AA%E5%8A%A8%E6%A0%A1%E5%9B%AD%E5%8D%8F%E8%AE%AE.md)
- [完美校园协议（水电查询）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/04-%E5%AE%8C%E7%BE%8E%E6%A0%A1%E5%9B%AD%E5%8D%8F%E8%AE%AE.md)
- [河南工业大学 教务 / 图书馆 / AI 系统协议](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/05-%E6%B2%B3%E5%8D%97%E5%B7%A5%E4%B8%9A%E5%A4%A7%E5%AD%A6%E6%95%99%E5%8A%A1%E5%9B%BE%E4%B9%A6%E9%A6%86AI%E5%8D%8F%E8%AE%AE.md)
- [闪动校园协议：能不能提交？—— 实测结论](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/06-%E9%97%AA%E5%8A%A8%E6%8F%90%E4%BA%A4%E5%8F%AF%E8%A1%8C%E6%80%A7%E5%AE%9E%E6%B5%8B.md)
- [学习通签到接口 · 实测纠正](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/07-%E5%AD%A6%E4%B9%A0%E9%80%9A%E7%AD%BE%E5%88%B0%E6%8E%A5%E5%8F%A3%E5%AE%9E%E6%B5%8B%E7%BA%A0%E6%AD%A3.md)
- [学习通：登录打通了 + 真实接口清单](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/08-%E5%AD%A6%E4%B9%A0%E9%80%9A%E7%99%BB%E5%BD%95%E4%B8%8E%E6%8E%A5%E5%8F%A3%E5%AE%9E%E6%B5%8B.md)
- [狐友（com.sohu.sohuhy）协议分析 → 刷浏览量实现](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/09-%E7%8B%90%E5%8F%8B%E5%8D%8F%E8%AE%AE%E4%B8%8E%E5%88%B7%E6%B5%8F%E8%A7%88.md)
- [狐友协议 v2 追加：登录链路与写接口（2026-10-25）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/10-%E7%8B%90%E5%8F%8B%E5%8D%8F%E8%AE%AE-%E7%99%BB%E5%BD%95%E4%B8%8E%E5%86%99%E6%8E%A5%E5%8F%A3%EF%BC%88v2%EF%BC%89.md)
- [全平台 · 狐友 App 协议（330000）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/%E5%85%A8%E5%B9%B3%E5%8F%B0/01-%E7%8B%90%E5%8F%8B.md)
- [全平台 · 河南工大教务系统协议（强智 jwglxt + CAS）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/%E5%85%A8%E5%B9%B3%E5%8F%B0/02-%E6%95%99%E5%8A%A1%E7%B3%BB%E7%BB%9F-%E5%BC%BA%E6%99%BA.md)
- [全平台 · 完美校园 · 智能水电协议](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/%E5%85%A8%E5%B9%B3%E5%8F%B0/03-%E5%AE%8C%E7%BE%8E%E6%A0%A1%E5%9B%AD.md)
- [全平台 · 超星学习通协议（只读）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/%E5%85%A8%E5%B9%B3%E5%8F%B0/04-%E5%AD%A6%E4%B9%A0%E9%80%9A.md)
- [全平台 · 闪动校园协议（8.6.8）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/%E5%85%A8%E5%B9%B3%E5%8F%B0/05-%E9%97%AA%E5%8A%A8%E6%A0%A1%E5%9B%AD.md)
- [全平台 · 河工大 AI（chat.haut.edu.cn / Dify）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/%E5%85%A8%E5%B9%B3%E5%8F%B0/06-%E6%B2%B3%E5%B7%A5%E5%A4%A7AI-Dify.md)
- [全平台 · huyou-node 面板 & AstrBot 插件接口](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/%E5%85%A8%E5%B9%B3%E5%8F%B0/07-QQ%E6%9C%BA%E5%99%A8%E4%BA%BA%E9%9D%A2%E6%9D%BF%E6%8E%A5%E5%8F%A3.md)
- [全平台 · 错误码与风控（跨平台）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/%E5%85%A8%E5%B9%B3%E5%8F%B0/08-%E9%94%99%E8%AF%AF%E7%A0%81%E4%B8%8E%E9%A3%8E%E6%8E%A7.md)
- [全平台 · 附录：抓包与复现](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/%E5%85%A8%E5%B9%B3%E5%8F%B0/%E9%99%84%E5%BD%95-%E6%8A%93%E5%8C%85%E4%B8%8E%E5%A4%8D%E7%8E%B0.md)

## 参考项目

本项目为原创整理：各平台协议由本人在自己的账号与设备上抓包、反编译与实测得出，文档里注明「已验 / 未验」，未直接引用第三方开源项目。社区里的同类实现（如闪动校园 8.6.8）用于交叉对照，列在上方「参考项目」。

本项目在设计与实现过程中参考了以下开源项目与技术资料：

- [闪动校园 8.6.8 社区实现](https://github.com/windyxyz/shandong_school-8.6.8) — windyxyz/shandong_school-8.6.8

感谢原作者的公开工作。

## 引用的资源与接口

- [胖乖生活接口（发码 / 登录 / 店铺 / 设备）](https://userapi.qiekj.com)
- [学习通网页登录入口](https://passport2.chaoxing.com)
- [学习通移动端接口（活动列表 / 签到）](https://mobilelearn.chaoxing.com)
- [闪动校园接口（run-front）](https://api.huachenjie.com/run-front)
- [完美校园智能水电 Servlet](https://xqh5.17wanxiao.com/smartWaterAndElectricityService/SWAEServlet)
- [河工大 AI 问答（Dify，OpenAI 兼容）](https://chat.haut.edu.cn)
- [河工大教务系统（强智 jwglxt）](https://jwglxt.haut.edu.cn)
- [狐友账号与护照签名入口](https://api.passport.sohu.com)
- [狐友内容接口（圈子 / 帖子）](https://h5-ol.sns.sohu.com)
- [open-meteo 天气接口（插件侧校园资讯，无需 key）](https://api.open-meteo.com/v1/forecast)

## 关于 Vibe Coding

先抓包再写代码：每条路径、每个参数名都对着实机流量核过，验不出来的地方在 docstring 里明写「没验」，宁可留白也不猜——这也是它被抽成独立包的原因。

> 本项目的开发方式属于 Vibe Coding：由人确定方向、结构与验收标准，AI 承担大量具体编码与排查，人负责逐项核对、跑通、改口径。代码按"能跑通、说得清"的标准交付，不假装是流水线工程。

## 现状与已知不足

四平台均有单测；胖乖发码、登录、店铺实测通，开锁只确认路径；闪动与学习通只给签名与构造器，提交类未做；境外 IP 还需国内中转。

## 交流

QQ 群：**1131347924**

<img src="assets/qq-group.png" width="240" alt="QQ 群二维码">

## 声明

- 本项目为个人学习与自用工具，代码仅供交流参考，请自行评估在你所在环境中的合规性。
- 仓库内不含任何真实账号、密钥、题库或他人隐私数据；示例配置中的凭据均为占位符。
- 与项目无关的第三方平台、商标、接口归各自所有者。
