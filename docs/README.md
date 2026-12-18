# 全平台协议文档库

校园平台与工具的移动端与 Web 接口协议（含数据格式与本地存储约定），逐条来自抓包、反编译与实测复现。**共 22 篇协议正文**，另附微信小程序抓包附录。每个平台尽量保留一份最新版；同一平台的多份实测在冲突处注明采信依据。

> 2026-12-18 更新：新增 20 工大体质监测、21 趣智校园、22 中国大学 MOOC 公开搜索；同步 04 完美校园的新版加密服务/登录/短信验证/度电折算/缴费边界（登录与缴费仍为静态还原），并清理 U 校园旧样本中的实例/课程/openId/媒体哈希等标识。公开算法常量与字段名保留。

已脱敏：手机号、学号、uid、token、cookie、签名、密钥、内网 IP、本机路径、题目/课程/实例/openId、音频/视频媒体哈希等一律占位符或合成值；**字段名、路径、参数顺序、签名拼接规则原样保留**，照着能复现。

## 协议正文

| # | 文档 | 覆盖内容 | 状态 |
|---|---|---|---|
| 01 | [狐友](https://github.com/XxxGBRCxxX/haut-protocol/blob/main/docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/01-狐友.md) | 搜狐狐友：三套签名（330009 / 330000 / 110502）、读接口、登录、发帖评论点赞、曝光埋点 | 部分验证 |
| 02 | [学习通](https://github.com/XxxGBRCxxX/haut-protocol/blob/main/docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/02-学习通.md) | 超星学习通 7.0.x：AES-128-ECB 登录取 cookie、公共参数与 `inf_enc`、视频上报与 `cxcid`、签到路径表 | 部分验证 |
| 03 | [闪动校园](https://github.com/XxxGBRCxxX/haut-protocol/blob/main/docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/03-闪动校园.md) | 阳光跑：登录、跑步数据提交、协议与数据合理性两层结论 | 已打通 |
| 04 | [完美校园](https://github.com/XxxGBRCxxX/haut-protocol/blob/main/docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/04-完美校园.md) | 宿舍水电只读查询（无登录、三层信封、剩余电量/电价/累计购电，单位已纠正为度）；新版 AES 加密服务、RSA/3DES 登录、短信验证码与 H5 缴费边界（静态还原，未真号走通） | 只读已实测；登录/缴费未真号复核 |
| 05 | [胖乖生活](https://github.com/XxxGBRCxxX/haut-protocol/blob/main/docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/05-胖乖生活.md) | 共享洗衣机：token、设备号绑定、门店与设备查询、开锁指令 | 部分验证 |
| 06 | [教务与校园 AI](https://github.com/XxxGBRCxxX/haut-protocol/blob/main/docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/06-教务与校园AI.md) | 强智教务、图书馆、Dify 校园 AI、全校空闲教室查询（`cdjy_cxKxcdlb`，字段待真号复核） | 部分验证 |
| 07 | [QQ 机器人与校园资讯](https://github.com/XxxGBRCxxX/haut-protocol/blob/main/docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/07-QQ机器人与校园资讯.md) | AstrBot 面板接口、插件路由、校园资讯抓取 | 已打通 |
| 08 | [跨平台通用约定](https://github.com/XxxGBRCxxX/haut-protocol/blob/main/docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/08-跨平台通用约定.md) | 抓包环境、证书固定绕过、通用错误码、复现顺序 | 方法沉淀 |
| 09 | [题库文件格式](https://github.com/XxxGBRCxxX/haut-protocol/blob/main/docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/09-题库格式.md) | 刷题宝典 `tiku.bank/1`：字段表、`answer` 写法、判分规则、最小示例、CSV/Anki 对照 | 已打通 |
| 10 | [在线学习平台](https://github.com/XxxGBRCxxX/haut-protocol/blob/main/docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/10-在线学习平台.md) | 智慧树/知到、雨课堂/学堂在线、U 校园、iTEST：SSO 登录换票与只读概览已接通，明细/答题未做 | 部分验证 |
| 11 | [工大信息聚合检索](https://github.com/XxxGBRCxxX/haut-protocol/blob/main/docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/11-工大信息聚合检索.md) | 校内栏目、必应、公众号、校园墙的检索接口 | 部分验证 |
| 12 | [社交平台与校园 App 接口](https://github.com/XxxGBRCxxX/haut-protocol/blob/main/docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/12-社交平台与校园App接口.md) | B 站接口合集、校园墙类 App 的摸法（差分验签）、跳转式检索边界 | 方法沉淀 |
| 13 | [U 校园 · 单平台深挖](https://github.com/XxxGBRCxxX/haut-protocol/blob/main/docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/13-U校园.md) | SSO cookie 鉴权、AES-128-ECB 双令牌、答案接口、限流冷却与九个开源实现差分 | 部分验证 |
| 14 | [U 校园 · 实测抓包记录](https://github.com/XxxGBRCxxX/haut-protocol/blob/main/docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/14-U校园实测抓包.md) | 8.9 视频打点直报：任务 / 事件 / 两条 Socket.IO 协议的样本记录 | 实测记录 |
| 15 | [校内网页与场馆预约](https://github.com/XxxGBRCxxX/haut-protocol/blob/main/docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/15-校内网页与场馆预约.md) | 学工四页、教务模块码、超星收件箱与场馆预约 | 部分验证 |
| 16 | [学工系统 · 违纪处分查询](https://github.com/XxxGBRCxxX/haut-protocol/blob/main/docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/16-学工违纪处分.md) | xgxt wjcf：CAS 会话、查询与成功码 | 部分验证 |
| 17 | [学工系统 · 请假记录与角色切换](https://github.com/XxxGBRCxxX/haut-protocol/blob/main/docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/17-学工请假与角色切换.md) | xgxt xsqjapp：请假记录与角色切换 | 部分验证 |
| 18 | [学工系统 · 节假日离校与荣誉称号](https://github.com/XxxGBRCxxX/haut-protocol/blob/main/docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/18-学工节假日离校与荣誉称号.md) | xgxt jjrlfxapp / rychapp | 部分验证 |
| 19 | [快递物流与取件码](https://github.com/XxxGBRCxxX/haut-protocol/blob/main/docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/19-快递物流与取件码.md) | 快递 100 查询、失败分类、本机取件码/出库码、短信识别与外卖边界 | 部分验证 |
| 20 | [工大体质监测](https://github.com/XxxGBRCxxX/haut-protocol/blob/main/docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/20-工大体质监测.md) | 体测 H5 登录（图形验证码）、Cookie 会话、`Report/getStudentScore` 成绩查询、小程序入口与字段规律 | 成绩查询链路已抓包核验；密码+验证码登录未真号单独走通 |
| 21 | [趣智校园](https://github.com/XxxGBRCxxX/haut-protocol/blob/main/docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/21-趣智校园.md) | 热水/直饮水只读查询：登录、MD5 密码处理、公共参数、钱包/账号/一卡通/项目接口 | 代码与单测完成；未真号联调 |
| 22 | [中国大学 MOOC 公开搜索](https://github.com/XxxGBRCxxX/haut-protocol/blob/main/docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/22-中国大学MOOC公开搜索.md) | 搜索页 `NTESSTUDYSI` Cookie、课程联想 RPC、公开字段与失败分类 | 公开搜索已验证基本回包 |

## 抓包附录

微信小程序抓包与静态分析的方法沉淀单独放在 [20-微信小程序抓包/README.md](https://github.com/XxxGBRCxxX/haut-protocol/blob/main/docs/%E5%8D%8F%E8%AE%AE%E6%96%87%E6%A1%A3/20-%E5%BE%AE%E4%BF%A1%E5%B0%8F%E7%A8%8B%E5%BA%8F%E6%8A%93%E5%8C%85/README.md)：PC 微信 Proxifier + mitmproxy、Android 系统 CA 与 Frida、小程序包解包定位接口、流量判别与整理、合规与常见问题。

## 怎么读

- **只想知道能不能做**：看每篇的「一、平台概览」表格或接口摘要。
- **要写代码**：直接跳到接口清单与请求示例；签名、加密与字段说明逐条给出。
- **踩坑排查**：看每篇的实测记录、失败分类与附录里的阴性结论。

## 状态口径

- **已打通 / 已实测**：端到端实测成功，关键路径有回包证据。
- **部分验证**：主链路通了，个别接口（多为写操作、登录或支付）只确认了参数契约或来自静态还原。
- **未真号联调 / 未验证**：代码、脚本或单测完成，但没有用真实账号走通；原文如实标明，不把推测写成结论。

## 说明

- 文档只描述网络层：请求构造、鉴权、字段、错误码与公开接口边界。
- 抓包与调试脚本按用途在各篇点名，不随文档分发；真实账号、Cookie、token、密码与个人标识不进入仓库。
- 本仓库同步渲染到个人站的协议文档页；工作区根目录 `docs/协议文档/` 与仓库 `docs/协议文档/` 内容一致。

旧版拆分文档已归档，不再维护。
