# 河工大 AI（chat.haut.edu.cn / Dify）

> 验证状态：🟡 代码在用（`astrbot_plugin_haut_ai`）。

## 1. 接口

| 接口 | 方法 | 说明 |
|---|---|---|
| `https://chat.haut.edu.cn/v1/chat/completions` | POST | OpenAI 兼容聊天，`stream:true` 走 SSE |
| `https://chat.haut.edu.cn/v1/models` | GET | 模型列表 |
| `https://chat.haut.edu.cn/chat/completions` | POST | 兼容旧路径 |

## 2. 请求

```json
{
  "model": "<模型名>",
  "messages": [{"role": "user", "content": "你好"}],
  "stream": true,
  "temperature": 0.7
}
```

请求头：`Authorization: Bearer <API_KEY>`、`Content-Type: application/json`。

## 3. 回包

- 非流式：`choices[0].message.content`；
- 流式：逐行 `data: {...}`，取 `choices[0].delta.content`，以 `data: [DONE]` 结束。

## 4. 坑

| 现象 | 原因 |
|---|---|
| 401 | API key 失效 / 没带 Bearer |
| 404 | 路径是 `/v1/chat/completions` 还是 `/chat/completions`，按部署版本 |
| 空回复 | 模型名不对，或该模型不支持流式 |
