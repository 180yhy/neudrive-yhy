# bdpan CLI 命令快速参考

## 认证命令

### login - 登录授权
```bash
bdpan login
```

### logout - 注销登录
```bash
bdpan logout
```

### whoami - 查看认证状态
```bash
bdpan whoami
```

---

## 文件操作命令

### upload - 上传文件

```bash
bdpan upload <local> <remote>
```

**示例：**
```bash
# 单文件上传
bdpan upload ./report.pdf report.pdf

# 文件夹上传
bdpan upload ./project/ project/

# 上传到子目录
bdpan upload ./data.tar.gz backup/data.tar.gz
```

### download - 下载文件

```bash
bdpan download <remote> <local>
```

**示例：**
```bash
# 单文件下载
bdpan download report.pdf ./downloaded-report.pdf

# 文件夹下载
bdpan download project/ ./project-restore/
```

### ls - 查看文件列表

```bash
bdpan ls [path]
```

**选项：**
- `--json`: JSON 格式输出

**示例：**
```bash
# 查看根目录
bdpan ls

# 查看子目录
bdpan ls backup

# JSON 输出
bdpan ls --json
```

### share - 创建分享链接

```bash
bdpan share <path>
```

**示例：**
```bash
# 分享文件
bdpan share report.pdf

# 分享文件夹
bdpan share project

# JSON 输出
bdpan share --json report.pdf
```

**输出格式：**
```
分享链接创建成功!
链接: https://pan.baidu.com/s/1xxxxxxx
提取码: abcd
有效期: 7 天
```

---

## 全局选项

| 选项 | 说明 |
|------|------|
| `--json` | JSON 格式输出 |
| `--help` | 显示帮助 |
| `--version` | 显示版本 |

---

## JSON 输出格式

### ls 命令输出

```json
[
  {
    "Name": "report.pdf",
    "IsDir": false,
    "Size": 1536000,
    "Modified": "2026-02-25T15:20:00Z"
  },
  {
    "Name": "documents",
    "IsDir": true,
    "Size": 0,
    "Modified": "2026-02-20T10:30:00Z"
  }
]
```

### share 命令输出

```json
{
  "link": "https://pan.baidu.com/s/1xxxxxxx",
  "password": "abcd",
  "expires_in": 7,
  "path": "/apps/bdpan/report.pdf"
}
```

---

## 路径规则

- 所有路径相对于应用根目录 `/apps/bdpan/`
- 支持相对路径: `backup/data.tar.gz`
- 支持绝对路径: `/apps/bdpan/backup/data.tar.gz`
- 路径穿越 `..` 会被自动阻止

---

## 配置文件位置

```
~/.config/bdpan/config.json
```

---

## 常见错误码

| 错误 | 说明 | 解决方案 |
|------|------|---------|
| Token expired | Token 过期 | 重新登录 |
| Path not allowed | 路径不在允许范围 | 使用 /apps/bdpan/ 下的路径 |
| File not found | 文件不存在 | 检查路径是否正确 |
| Share API not available | 分享接口未开通 | 购买百度网盘开放平台服务 |
