# 方案一：电脑微信 + Proxifier + mitmproxy

## 为什么优先用电脑微信

- 不用 Root，不用改手机证书；失败时回滚简单。
- 电脑版微信把小程序跑在 `WeChatAppEx.exe`（小作文/小程序容器进程）里，用 Proxifier 按进程名劫持流量，不依赖系统代理是否生效。
- 手机端微信仍可用于确认小程序入口、扫码登录和查看页面展示。

## 步骤

### 1. 启动 mitmproxy

```powershell
# 任选其一
mitmweb --listen-host 0.0.0.0 --listen-port 8080
# 或只开命令行
mitmproxy --listen-host 0.0.0.0 --listen-port 8080
```

- 浏览器打开 `http://127.0.0.1:8080` 进入 `mitmweb` 界面。
- 首次启动会在 `%USERPROFILE%\.mitmproxy\` 生成 CA：
  - `mitmproxy-ca-cert.cer`（Windows 证书导入用）
  - `mitmproxy-ca-cert.pem`（Python/curl 等用）

### 2. 安装 CA 到 Windows 受信任根

```powershell
# 以管理员 PowerShell 执行
Import-Certificate -FilePath "$env:USERPROFILE\.mitmproxy\mitmproxy-ca-cert.cer" `
  -CertStoreLocation Cert:\LocalMachine\Root
```

导入后重启微信和 `WeChatAppEx.exe`。不要用「仅当前用户」的证书存储来试，Chromium 容器经常不认。

### 3. 配置 Proxifier

1. 新建代理服务器：地址 `127.0.0.1`，端口 `8080`，协议 `HTTPS`。
2. 新建 Proxification Rules，建议两条：
   - 名称：`WeChat MiniProgram`
   - 应用程序：`WeChat.exe;WeChatAppEx.exe;Weixin.exe`
   - Action：`Proxy 127.0.0.1:8080`
   - 其他程序走 Direct。
3. 若新版微信进程名不同，先打开任务管理器 → 详细信息，确认小程序打开后新增的 `WeChat*` / `Weixin*` 进程，全部加入规则。

### 4. 打开小程序并触发查询

1. 电脑微信登录后搜公众号「工大体育」，进入菜单里的「体测小程序」。
2. 如提示登录/绑定，先在手机上完成正常登录；电脑端只负责发请求。
3. 依次点：体测成绩 → 选择学年 → 刷新/查询 → 点开各单项详情（每一步都会产生请求）。
4. 在 mitmweb 的 Flow 列表里按域名筛选，或直接看左侧新出现的请求。

常用过滤表达式：

```text
~u ^https?://
~u /(api|app|wx|mini|sport|score|test|physical)/
~m POST
~hs Authorization
```

### 5. 识别体测接口

优先关注：

- 域名不是 `*.weixin.qq.com`、`*.qq.com` 的第三方业务域名（学校体测平台）。
- 返回 JSON 中包含 `score`、`total`、`physical`、`item`、`student`、`term` 等字段。
- 响应大小几十 KB、包含多门项目成绩的请求通常是「成绩列表」；点单个项目时出现的是「详情」接口。

找到后右键 → Copy as cURL 或 Save → 导出 HAR；`mitmproxy` 里可以用 `e` 导出当前 flow。

### 6. 验证接口

用筛选后的 cURL 在电脑上重放一次（去掉 `cookie` 前先备份）。如果返回 401/302，说明依赖微信会话 cookie 或一次性登录票据：保留完整请求头，不要只复制 URL。`wx.login` 的 code 本身只能用一次，不要把它当作固定 token。

## 优点与限制

- 优点：不改手机、不留系统证书；同一 Wi-Fi 下可长期复查。
- 限制：
  - 若 `WeChatAppEx.exe` 使用独立证书校验（证书固定/Pinning），TLS 握手会失败，mitmproxy 只看到 CONNECT。换安卓方案或先做包解包找接口。
  - 如果小程序走 QUIC/HTTP3 或自研 TCP 通道，Proxifier 只能看到连接目标，需要回到安卓抓包或解包确认。
  - 新版 PC 微信可能拒绝系统根证书；此时用 Frida/Android 方案或在电脑上启用 Proxifier 的原始 TCP 捕获配合 `mitmdump` 做 TLS 失败诊断。

## 回滚

```powershell
# 删除本次 Proxifier 规则；如不再抓包，移除证书
Get-ChildItem Cert:\LocalMachine\Root | Where-Object {
  $_.Subject -like "*mitmproxy*"
} | Remove-Item
```
