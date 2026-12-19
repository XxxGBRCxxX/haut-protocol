# 全平台协议文档库

> 校园平台协议的自写实现与文档库

![platform](https://img.shields.io/badge/platform-Windows-0ea5e9) ![platform](https://img.shields.io/badge/platform-Linux-64748b) ![stack](https://img.shields.io/badge/stack-Python-94a3b8) ![stack](https://img.shields.io/badge/stack-JavaScript-94a3b8) ![stack](https://img.shields.io/badge/stack-Node.js-94a3b8)

## 简介

校园平台与工具协议实测库，22 篇协议正文加微信小程序抓包附录，覆盖学习、教务、学工、快递物流与校园服务；2026-12-18 更新完美校园新版加密/登录/度电折算/缴费边界、工大体质监测 H5 抓包核验、趣智校园只读查询与 MOOC 公开搜索。2026-12-19 再更新：第 16 篇补入校园门户匿名接口、信息公开原生解析、学工档案只读协议页与信息中心小时缓存说明，并补回脱敏规则。2026-12-19 晚间再更新：第 16 篇第 5 节扩为电费与学习通小时缓存，补 WanxiaoCache 与 XxtCacheCodec 的 key、手动刷新、失败回退与 285ms 开屏说明。2026-12-19 再更新：第 16 篇补第 6 节 U校园原生登录/书架协议与第 7 节运营商短信、我的页提醒说明。

**要点**

- 同一套协议只留一份实现，bot、App 与服务都调它
- 香港机房调不通就加 relay，让国内机器替它出网
- 开锁只确认路径存在，没真开过——不拿别人的机器试
- 认不出的错误照抄原文，绝不编一句「网络不好」糊弄
- 取件码只存本机：协议文档写清数据格式、去重与转义，不上传任何验证码或账号

## 功能（共 32 项）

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

### 协议文档库（14）

- **22 篇协议文档** — docs/协议文档 01–22 共 22 篇协议正文，另有微信小程序抓包附录：涵盖狐友、学习通、闪动校园、完美校园（新版加密/登录/度电/缴费边界）、教务、在线学习、学工、快递取件码、工大体质监测、趣智校园与 MOOC；账号凭证、个人标识统一占位。
- **U 校园深挖** — 单平台一篇：SSO cookie 鉴权、内容 AES-128-ECB 双令牌解密、答案接口、限流码 600001/600002 的冷却模型、老/新两个提交端点的请求体逐字样例，以及九个开源实现的差分表。
- **验证标记** — 每篇标已实测、代码在用未复测、待抓包三档；待抓包的条目只是线索不是结论，照抄有风险，这个区分写在每份文档开头。
- **平台索引与口径冲突** — 总入口按平台列包名、域名、覆盖项目与验证程度，并登记三处已知口径冲突，读之前先知道哪一份更可信、该以谁为准。
- **跨平台错误码** — 狐友、B 站、教务的常见状态码与处置方式收在一篇，配风控说明，避免把对面拒绝当成连不上、让用户白重试一晚上。
- **抓包附录** — Charles 与 mitmproxy 的抓包环境、Android 7 以上证书要装进系统信任区或用可调试包、签名怎么复现、以及踩过的常见坑。
- **学工系统协议** — 违纪处分、请假记录与角色切换、节假日离校与荣誉称号分别成篇，写清 CAS 会话、应用角色切换、成功码与只读白名单。
- **快递与取件码协议** — 快递 100 查询 URL、参数、请求头、成功判据与失败分类，以及本机取件码 / 出库码的字段、转义、数量上限与去重规则。
- **iTEST 只读概览** — 学校统一认证登录、换票后只读读取 iTEST 概览；明细、答题与提交未接。
- **全校空闲教室** — 正方教务 cdjy_cxKxcdlb 查询表单、节次编码与回包字段，标明确待真号复核。
- **短信识别取件码与外卖** — 短信只在本机解析，取件码/出库码、单号、外卖平台、预计时间、地点与骑手字段规则；三家外卖无免登录 API。
- **完美校园新版登录与缴费边界** — SWAEEncryptServlet 的 AES-128-ECB、RSA-1024 交换密钥与 3DES/CBC 登录、新设备短信验证码（checkBeforeSendRegisterCode / gainMatrixCaptcha543 / registerUsersByTelAndLoginNew），以及 H5 缴费依赖官方 App/小程序注入的 outid/openId 与登录态；静态还原，未真号走通。
- **工大体质监测 H5** — 真实小程序会话抓包核验：登录 getToken/verify/login、Cookie 会话、checkLogin 与 Report/getStudentScore；覆盖成绩字段、状态码与总分浮点显示；未用真实密码单独验证登录表单。
- **趣智校园与 MOOC** — 趣智校园只读查询（MD5 大写后 10 位密码、公共参数、钱包/账号/一卡通/项目）；中国大学 MOOC 公开搜索（NTESSTUDYSI Cookie + courseSuggestionBean.listSimapleCourseDto.rpc）。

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

- [全平台协议文档库 · 索引](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/README.md)
- [01 狐友协议（三套签名 · 读接口 · 发帖评论 · 曝光埋点）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/01-%E7%8B%90%E5%8F%8B.md)
- [02 学习通协议（7.0.x · AES 登录 · 公共参数 · 视频上报）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/02-%E5%AD%A6%E4%B9%A0%E9%80%9A.md)
- [03 闪动校园协议（登录 · 跑步提交 · 两层结论）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/03-%E9%97%AA%E5%8A%A8%E6%A0%A1%E5%9B%AD.md)
- [04 完美校园协议（水电查询 · 度/电费 · 加密登录 · 短信验证 · 缴费边界）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/04-%E5%AE%8C%E7%BE%8E%E6%A0%A1%E5%9B%AD.md)
- [05 胖乖生活协议（1.143.1 · 设备绑定 · 开锁指令）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/05-%E8%83%96%E4%B9%96%E7%94%9F%E6%B4%BB.md)
- [06 教务与校园 AI 协议（强智 · 图书馆 · Dify · 全校空闲教室）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/06-%E6%95%99%E5%8A%A1%E4%B8%8E%E6%A0%A1%E5%9B%ADAI.md)
- [07 QQ 机器人与校园资讯（面板接口 · 插件路由）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/07-QQ%E6%9C%BA%E5%99%A8%E4%BA%BA%E4%B8%8E%E6%A0%A1%E5%9B%AD%E8%B5%84%E8%AE%AF.md)
- [08 跨平台通用约定（抓包 · 证书 · 错误码 · 复现顺序）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/08-%E8%B7%A8%E5%B9%B3%E5%8F%B0%E9%80%9A%E7%94%A8%E7%BA%A6%E5%AE%9A.md)
- [09 题库文件格式（tiku.bank/1 · 字段表 · 判分规则 · 最小示例）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/09-%E9%A2%98%E5%BA%93%E6%A0%BC%E5%BC%8F.md)
- [10 在线学习平台协议（智慧树 · 雨课堂 · U 校园 · iTEST）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/10-%E5%9C%A8%E7%BA%BF%E5%AD%A6%E4%B9%A0%E5%B9%B3%E5%8F%B0.md)
- [11 工大信息聚合检索协议（校内栏目 · 必应 · 公众号 · 校园墙）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/11-%E5%B7%A5%E5%A4%A7%E4%BF%A1%E6%81%AF%E8%81%9A%E5%90%88%E6%A3%80%E7%B4%A2.md)
- [12 社交平台与校园 App 接口（B 站接口合集 · 校园墙怎么摸 · 差分验签）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/12-%E7%A4%BE%E4%BA%A4%E5%B9%B3%E5%8F%B0%E4%B8%8E%E6%A0%A1%E5%9B%ADApp%E6%8E%A5%E5%8F%A3.md)
- [U 校园 · 单平台深挖](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/13-U%E6%A0%A1%E5%9B%AD.md)
- [U 校园 · 实测抓包记录](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/14-U%E6%A0%A1%E5%9B%AD%E5%AE%9E%E6%B5%8B%E6%8A%93%E5%8C%85.md)
- [15 校内网页与场馆预约（学工四页 · 教务模块码 · 超星收件箱与场馆）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/15-%E6%A0%A1%E5%86%85%E7%BD%91%E9%A1%B5%E4%B8%8E%E5%9C%BA%E9%A6%86%E9%A2%84%E7%BA%A6.md)
- [学工系统 · 违纪处分查询（xgxt wjcf）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/16-%E5%AD%A6%E5%B7%A5%E8%BF%9D%E7%BA%AA%E5%A4%84%E5%88%86.md)
- [学工系统 · 请假记录与角色切换（xgxt xsqjapp）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/17-%E5%AD%A6%E5%B7%A5%E8%AF%B7%E5%81%87%E4%B8%8E%E8%A7%92%E8%89%B2%E5%88%87%E6%8D%A2.md)
- [学工系统 · 节假日离校与荣誉称号（xgxt jjrlfxapp / rychapp）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/18-%E5%AD%A6%E5%B7%A5%E8%8A%82%E5%81%87%E6%97%A5%E7%A6%BB%E6%A0%A1%E4%B8%8E%E8%8D%A3%E8%AA%89%E7%A7%B0%E5%8F%B7.md)
- [快递物流与取件码（kuaidi100 · 本机取件码 · 短信识别 · 外卖）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/19-%E5%BF%AB%E9%80%92%E7%89%A9%E6%B5%81%E4%B8%8E%E5%8F%96%E4%BB%B6%E7%A0%81.md)
- [20 工大体质监测协议（体测 H5 登录 · 图形验证码 · Cookie 查分）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/20-%E5%B7%A5%E5%A4%A7%E4%BD%93%E8%B4%A8%E7%9B%91%E6%B5%8B.md)
- [21 趣智校园协议（热水/直饮水余额只读 · 账号/一卡通）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/21-%E8%B6%A3%E6%99%BA%E6%A0%A1%E5%9B%AD.md)
- [22 中国大学 MOOC 公开搜索协议（搜索页 Cookie · 课程联想）](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/22-%E4%B8%AD%E5%9B%BD%E5%A4%A7%E5%AD%A6MOOC%E5%85%AC%E5%BC%80%E6%90%9C%E7%B4%A2.md)
- [20 微信小程序抓包 · 抓包附录索引](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/20-%E5%BE%AE%E4%BF%A1%E5%B0%8F%E7%A8%8B%E5%BA%8F%E6%8A%93%E5%8C%85/README.md)
- [抓包附录 01 · PC 微信 Proxifier + mitmproxy](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/20-%E5%BE%AE%E4%BF%A1%E5%B0%8F%E7%A8%8B%E5%BA%8F%E6%8A%93%E5%8C%85/01-PC%E5%BE%AE%E4%BF%A1-Proxifier-mitmproxy.md)
- [抓包附录 02 · Android 系统 CA 与 Frida](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/20-%E5%BE%AE%E4%BF%A1%E5%B0%8F%E7%A8%8B%E5%BA%8F%E6%8A%93%E5%8C%85/02-Android-%E7%B3%BB%E7%BB%9FCA%E4%B8%8EFrida.md)
- [抓包附录 03 · 小程序包解包定位接口](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/20-%E5%BE%AE%E4%BF%A1%E5%B0%8F%E7%A8%8B%E5%BA%8F%E6%8A%93%E5%8C%85/03-%E5%B0%8F%E7%A8%8B%E5%BA%8F%E5%8C%85%E8%A7%A3%E5%8C%85%E5%AE%9A%E4%BD%8D%E6%8E%A5%E5%8F%A3.md)
- [抓包附录 04 · 流量判别与接口整理](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/20-%E5%BE%AE%E4%BF%A1%E5%B0%8F%E7%A8%8B%E5%BA%8F%E6%8A%93%E5%8C%85/04-%E6%B5%81%E9%87%8F%E5%88%A4%E5%88%AB%E4%B8%8E%E6%8E%A5%E5%8F%A3%E6%95%B4%E7%90%86.md)
- [抓包附录 05 · 合规与常见问题](docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/20-%E5%BE%AE%E4%BF%A1%E5%B0%8F%E7%A8%8B%E5%BA%8F%E6%8A%93%E5%8C%85/05-%E5%90%88%E8%A7%84%E4%B8%8E%E5%B8%B8%E8%A7%81%E9%97%AE%E9%A2%98.md)

## 参考项目

本项目为原创整理：各平台协议由本人在自己的账号与设备上抓包、反编译与实测得出，文档里注明「已验 / 未验」，未直接引用第三方开源项目。社区里的同类实现（如闪动校园 8.6.8）用于交叉对照，列在上方「参考项目」。

本项目在设计与实现过程中参考了以下开源项目与技术资料：

- [闪动校园 8.6.8 社区实现](https://github.com/windyxyz/shandong_school-8.6.8) — windyxyz/shandong_school-8.6.8
- [fuqiuluo/wanxiao-campus](https://github.com/fuqiuluo/wanxiao-campus) — 完美校园新版加密与登录协议参考（静态对照，未直接复用代码）
- [yehu-imei/linyu](https://github.com/yehu-imei/linyu) — 趣智校园公开协议参考
- [ginnnnnncc/GinsMooc](https://github.com/ginnnnnncc/GinsMooc) — MOOC 协议资料参考（未接入自动答题）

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
- [完美校园新版智能水电（AES）](https://xqh5.17wanxiao.com/smartWaterAndElectricityService/SWAEEncryptServlet)
- [工大体质监测 H5 接口](https://tzjc.haut.edu.cn/bdlp_h5_fitness_test/public/index.php)
- [趣智校园接口](https://v3-api.china-qzxy.cn)
- [中国大学 MOOC](https://www.icourse163.org)

## 关于 Vibe Coding

先抓包再写代码：每条路径、每个参数名都对着实机流量核过，验不出来的地方在 docstring 里明写「没验」，宁可留白也不猜——这也是它被抽成独立包的原因。

> 本项目的开发方式属于 Vibe Coding：由人确定方向、结构与验收标准，AI 承担大量具体编码与排查，人负责逐项核对、跑通、改口径。代码按"能跑通、说得清"的标准交付，不假装是流水线工程。

## 现状与已知不足

最新补充（2026-12-19）：更新第 16 篇《校内入口、请假演练与学习通活动补充》第 6–7 节——U校园 SSO 登录与书架、运营商短信与我页提醒；原文 1–5 节及其它协议不变。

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