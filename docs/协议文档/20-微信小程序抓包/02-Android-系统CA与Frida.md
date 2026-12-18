# 方案二：安卓系统 CA + 全局代理 / Frida

## 适用场景

- PC 微信不可用或证书固定导致无法解密。
- 你有一台自己的 Root 测试机/模拟器，愿意临时修改系统证书。

## 路线 A：Root + 系统 CA

Android 7 以后 App 默认只信任系统 CA，不信任用户安装的 CA，所以必须把 mitmproxy CA 放进系统目录或 Magisk 模块。

```bash
# 1. 从电脑取 CA，并计算 Android 证书名（subject_hash_old）
openssl x509 -inform PEM -subject_hash_old -in mitmproxy-ca-cert.pem | head -1
# 假设得到 8f6b2f3a，则：
cp mitmproxy-ca-cert.pem 8f6b2f3a.0
adb root
adb remount
adb push 8f6b2f3a.0 /system/etc/security/cacerts/
adb shell chmod 644 /system/etc/security/cacerts/8f6b2f3a.0
adb reboot
```

没有 Root 但有 Magisk：安装 `AlwaysTrustUserCerts` 或 `Move Certificates` 类模块后按模块说明操作；模拟器可用 `-writable-system` 启动后 remount。

代理设置二选一：

```bash
# Wi-Fi 代理（部分微信页面不跟随，需和全局 VPN 叠加）
adb shell settings put global http_proxy 10.0.2.2:8080
# 更稳妥：使用 PCAPdroid/Tun 模式或手机 Wi-Fi 高级设置 = 电脑局域网 IP:8080
```

然后打开微信 → 公众号「工大体育」→ 体测小程序，逐页点击。抓完后清理代理：

```bash
adb shell settings put global http_proxy :0
```

## 路线 B：Frida（证书固定时）

前置：Android 设备架构匹配 `frida-server`，已 root，能启动并 attach 到微信进程。

```bash
frida-ps -U | grep -iE 'com.tencent.mm|appbrand'
# 常见进程：com.tencent.mm、com.tencent.mm:appbrand0
# 方式 1：r0capture 脚本打印所有 Java 层 HTTP/TLS 调用（避免先做 MITM）
frida -U -f com.tencent.mm -l r0capture.js --no-pause
# 方式 2：objection 禁用 SSL Pinning（仅测试机）
objection -g com.tencent.mm explore
android sslpinning disable
```

注意：

- 微信是加固/多进程应用，默认 spawn 主进程可能来不及注入小程序容器。可在 `frida-ps -U` 找到 `:appbrand0` 后再 attach，或使用 `frida -U -n "com.tencent.mm:appbrand0" -l hook.js`。
- 通用 SSL 绕过脚本只覆盖 Java `TrustManager`，若校验在 Cronet/原生库中会失效；需要按错误堆栈定位后 hook，不要盲猜。
- 只在自己账号会话下抓取；不要在公共网络或共享设备上保存含手机号、学号、cookie 的完整流量。

## 最省事的组合

1. 系统 CA 解决 Java/WebView 层 HTTP 信任；
2. 手机 Wi-Fi 代理到 `mitmweb`；
3. 若 CONNECT 失败，先在 PC 微信或 `.wxapkg` 解包中拿接口路径，再用 Frida 只打印请求/响应体。

## 收尾

- 删除 `/system/etc/security/cacerts/<hash>.0` 或停用 Magisk 模块。
- 清除 `http_proxy` 设置，重启微信。
- 不把 `frida-server` 和脚本长期留在日常主力机。
