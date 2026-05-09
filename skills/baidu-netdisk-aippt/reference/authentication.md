# 认证流程

## OAuth 2.0 授权码模式

AI PPT 接口使用百度网盘开放平台标准 OAuth 2.0 认证。

### 获取授权码

**请求：**

```
GET https://openapi.baidu.com/oauth/2.0/authorize
```

| 参数 | 值 | 说明 |
|------|------|------|
| `response_type` | `code` | 固定值 |
| `client_id` | `<AppKey>` | 应用的 AppKey |
| `redirect_uri` | `<回调地址>` | 注册时填写的回调地址，命令行场景可使用 `oob` |
| `scope` | `basic,netdisk` | 权限范围 |

用户在浏览器中完成授权后，获得授权码（10 分钟有效，一次性使用）。

### 获取 access_token

**请求：**

```
GET https://openapi.baidu.com/oauth/2.0/token
```

| 参数 | 值 | 说明 |
|------|------|------|
| `grant_type` | `authorization_code` | 固定值 |
| `code` | `<授权码>` | 上一步获取的授权码 |
| `client_id` | `<AppKey>` | 应用的 AppKey |
| `client_secret` | `<SecretKey>` | 应用的 SecretKey |
| `redirect_uri` | `<回调地址>` | 需与获取授权码时一致 |

**成功响应：**

```json
{
  "expires_in": 2592000,
  "refresh_token": "122.xxx...",
  "access_token": "121.xxx...",
  "session_secret": "",
  "session_key": "",
  "scope": "basic netdisk"
}
```

### 刷新 access_token

**请求：**

```
GET https://openapi.baidu.com/oauth/2.0/token
```

| 参数 | 值 | 说明 |
|------|------|------|
| `grant_type` | `refresh_token` | 固定值 |
| `refresh_token` | `<refresh_token>` | 上次获取的 refresh_token |
| `client_id` | `<AppKey>` | 应用的 AppKey |
| `client_secret` | `<SecretKey>` | 应用的 SecretKey |

### Token 有效期

| Token 类型 | 有效期 | 说明 |
|-----------|--------|------|
| access_token | 30 天（2,592,000 秒） | 过期需刷新 |
| refresh_token | 10 年 | 每次刷新后会返回新的 refresh_token（一次性使用） |
| 授权码 | 10 分钟 | 一次性使用 |

### 试用账号

个人开发者可使用试用 client_id：

```
client_id: QHOuRXiepJBMjtk0esLhrPoNlQyYd0mF
```

限制：最多 10 个授权用户，每小时 10 次请求。

### 重要提示

- 所有 API 请求必须携带 Header：`User-Agent: pan.baidu.com`
- access_token 通过 Query 参数传递：`?access_token=<YOUR_TOKEN>`
- 授权码和 refresh_token 均为一次性使用
