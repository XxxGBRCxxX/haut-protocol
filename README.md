# 全平台协议文档库

> 校园平台协议的自写实现与文档库

![platform](https://img.shields.io/badge/platform-Windows-0ea5e9) ![platform](https://img.shields.io/badge/platform-Linux-64748b) ![stack](https://img.shields.io/badge/stack-Python-94a3b8) ![stack](https://img.shields.io/badge/stack-JavaScript-94a3b8) ![stack](https://img.shields.io/badge/stack-Node.js-94a3b8)

## 简介

把胖乖生活、学习通、闪动校园、完美校园四个平台从真机流量里逆出来的协议收成一份纯标准库的 Python 包：统一四种结果状态、可关代理的 HTTP 层、请求追踪与自写 AES，再包一层零依赖 REST 服务给 App 和 QQ bot 调；旁边还整理了一份 26 篇的协议文档库（散稿 13 篇 + 整合版 13 篇），覆盖十个平台的接口、错误码与抓包复现（U 校园另有一篇单平台深挖）。每篇文档页自带 curl 式调试台（浏览器直发 + 一键复制 curl），并补齐 U 校园深挖与实测抓包两篇。

**要点**

- 同一套协议只留一份实现，bot、App 与服务都调它
- 香港机房调不通就加 relay，让国内机器替它出网
- 开锁只确认路径存在，没真开过——不拿别人的机器试
- 认不出的错误照抄原文，绝不编一句「网络不好」糊弄

## 功能（共 24 项）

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

### 协议文档库（6）

- **四套子文档** — docs 下 26 篇（散稿 01–13 共 13 篇 + 整合 13 篇，含 09 题库文件格式、13 U 校园）：按平台写的散稿 01 到 13、全平台整合版八平台加错误码与附录、面向机器人插件的插件协议、狐友单平台深挖的 v2 十篇。
- **U 校园深挖** — 单平台一篇：SSO cookie 鉴权、内容 AES-128-ECB 双令牌解密、答案接口、限流码 600001/600002 的冷却模型、老/新两个提交端点的请求体逐字样例，以及九个开源实现的差分表。
- **验证标记** — 每篇标已实测、代码在用未复测、待抓包三档；待抓包的条目只是线索不是结论，照抄有风险，这个区分写在每份文档开头。
- **平台索引与口径冲突** — 总入口按平台列包名、域名、覆盖项目与验证程度，并登记三处已知口径冲突，读之前先知道哪一份更可信、该以谁为准。
- **跨平台错误码** — 狐友、B 站、教务的常见状态码与处置方式收在一篇，配风控说明，避免把对面拒绝当成连不上、让用户白重试一晚上。
- **抓包附录** — Charles 与 mitmproxy 的抓包环境、Android 7 以上证书要装进系统信任区或用可调试包、签名怎么复现、以及踩过的常见坑。

### 文档与调试（1）

- **文档页在线调试** — 每篇文档末尾带一个 curl 式调试台：自动列出本篇出现的地址，填请求头就能在浏览器里直接发，看清状态码、耗时、字节数与回包前 4000 字；被 CORS 拦下的点「复制 curl」到终端跑。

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

- [狐友协议（三套签名 · 读接口 · 发帖评论 · 曝光埋点）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/01-%E7%8B%90%E5%8F%8B.md)
- [学习通协议（7.0.x · AES 登录 · 公共参数 · 视频上报）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/02-%E5%AD%A6%E4%B9%A0%E9%80%9A.md)
- [闪动校园协议（登录 · 跑步提交 · 两层结论）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/03-%E9%97%AA%E5%8A%A8%E6%A0%A1%E5%9B%AD.md)
- [完美校园协议（水电费 · 三层信封 · 无签名）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/04-%E5%AE%8C%E7%BE%8E%E6%A0%A1%E5%9B%AD.md)
- [胖乖生活协议（1.143.1 · 设备绑定 · 开锁指令）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/05-%E8%83%96%E4%B9%96%E7%94%9F%E6%B4%BB.md)
- [教务与校园 AI 协议（强智 · 图书馆 · Dify）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/06-%E6%95%99%E5%8A%A1%E4%B8%8E%E6%A0%A1%E5%9B%ADAI.md)
- [QQ 机器人与校园资讯（面板接口 · 插件路由）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/07-QQ%E6%9C%BA%E5%99%A8%E4%BA%BA%E4%B8%8E%E6%A0%A1%E5%9B%AD%E8%B5%84%E8%AE%AF.md)
- [跨平台通用约定（抓包 · 证书 · 错误码 · 复现顺序）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/08-%E8%B7%A8%E5%B9%B3%E5%8F%B0%E9%80%9A%E7%94%A8%E7%BA%A6%E5%AE%9A.md)
- [题库文件格式（tiku.bank/1 · 字段表 · 判分规则 · 最小示例）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/09-%E9%A2%98%E5%BA%93%E6%A0%BC%E5%BC%8F.md)
- [在线学习平台协议（智慧树 · 雨课堂 · U 校园 · iTEST）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/10-%E5%9C%A8%E7%BA%BF%E5%AD%A6%E4%B9%A0%E5%B9%B3%E5%8F%B0.md)
- [工大信息聚合检索协议（校内栏目 · 必应 · 公众号 · 校园墙）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/11-%E5%B7%A5%E5%A4%A7%E4%BF%A1%E6%81%AF%E8%81%9A%E5%90%88%E6%A3%80%E7%B4%A2.md)
- [社交平台与校园 App 接口（B 站接口合集 · 校园墙怎么摸 · 差分验签）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/12-%E7%A4%BE%E4%BA%A4%E5%B9%B3%E5%8F%B0%E4%B8%8E%E6%A0%A1%E5%9B%ADApp%E6%8E%A5%E5%8F%A3.md)
- [U 校园 · 单平台深挖](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/13-U%E6%A0%A1%E5%9B%AD.md)
- [U 校园 · 实测抓包记录](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/14-U%E6%A0%A1%E5%9B%AD%E5%AE%9E%E6%B5%8B%E6%8A%93%E5%8C%85.md)
- [校内网页与场馆预约（学工四页 · 教务模块码 · 超星收件箱与场馆）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/15-%E6%A0%A1%E5%86%85%E7%BD%91%E9%A1%B5%E4%B8%8E%E5%9C%BA%E9%A6%86%E9%A2%84%E7%BA%A6.md)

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


<!-- kit:limits:begin -->

## 已知限制

- 所有接口都是自测记录，学校升级后可能失效，文档里标了「最后验证」时间。
- 不含任何真实凭据、Cookie 或学号，示例中的值一律是占位符。
- 部分接口只在校园网内可达，公网复现需要先连学校 VPN。

<!-- kit:limits:end -->

<!-- kit:footer -->

---

## 许可证

本仓库以 **MIT** 许可发布，见 [LICENSE](LICENSE)。转载、二次开发请保留版权声明。

## 反馈

- 问题与建议：本仓库 Issues
- 交流群：QQ 群 **1131347924**（[一键加群](https://qm.qq.com/q/6AIIn87Luo)）