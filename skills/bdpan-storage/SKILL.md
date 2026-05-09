---
name: bdpan-storage
version: v1.1.0
description: 上传文件/文件夹到百度网盘并生成分享链接，从云端或分享链接下载文件。当用户说"上传并分享"、"存储分享"、"分享文件"、"从网盘下载"、"从分享链接下载"、"上传到百度网盘"、"保存到网盘"、"网盘分享"、"备份到网盘"、"同步到百度云"、"upload to cloud"、"share file"、"download from share link"时使用。
---

# 百度网盘存储

将本地文件或文件夹上传到百度网盘（`/apps/bdpan/` 目录）并自动生成 7 天有效期的分享链接。同时支持从云端下载文件。

## 核心功能

| 功能 | 说明 | 限制 |
|------|------|------|
| 上传 | 上传文件/文件夹到 `/apps/bdpan/` | - |
| 分享 | 生成分享链接（7 天有效期） | 需购买百度网盘开放平台付费服务 |
| 下载 | 从云端下载文件/文件夹 | - |
| 分享链接下载 | 从百度网盘分享链接转存并下载 | 需要分享 API 服务 |
| 列表 | 查看已上传文件 | - |
| 认证 | 登录、注销、查看状态 | - |
| 初始化 | 显示安装和配置信息 | - |

## 快速开始

### 安装

```bash
cd skills/bdpan-storage
bash scripts/install.sh
```

### 登录（OOB 模式）

非 GUI 环境下，使用登录脚本：

```bash
bash scripts/login.sh
```

脚本会自动：
1. 获取授权链接并展示
2. 等待用户在浏览器中完成授权
3. 输入授权码完成登录

**手动方式：**

```bash
# 1. 获取授权链接
AUTH_URL=$(bdpan login --get-auth-url)
echo "请访问: $AUTH_URL"

# 2. 等待用户输入授权码
read -p "请输入授权码: " CODE

# 3. 完成登录
bdpan login --set-code "$CODE"
```

> 详细认证流程请参考 [authentication.md](./reference/authentication.md)

### 验证

```bash
bdpan whoami
```

**输出示例（v3.4.0+）**：
```
认证状态: 已登录
用户名: your_username
Token 有效期至: 2026-04-04 10:30:00
```

### 初始化

查看安装和配置信息：

```bash
bdpan init
```

**输出示例**：
```
bdpan 安装信息
────────────────────────────
安装路径: /home/user/.local/bin/bdpan
配置路径: /home/user/.config/bdpan/config.json

PATH 配置建议:
  export PATH="$HOME/.local/bin:$PATH"
```

## 授权码识别

### 授权码格式

百度网盘 OOB 授权码格式：**32 位十六进制字符**

**格式说明**：
- 长度：32 个字符
- 字符集：a-f, A-F, 0-9
- 不区分大小写
- 正则表达式：`^[a-fA-F0-9]{32}$`

**示例**：
```
ca0ee3070f75d0246357e5c74d525bda
```

### 授权码处理流程

当用户发送 32 位十六进制字符串时，**需要先进行上下文验证**：

#### 上下文验证

检查用户消息中是否包含以下上下文关键词：
- "登录"、"授权"、"auth"、"code"
- "授权码"、"授权"
- "bdpan"、"百度网盘"

**如果用户消息中包含以上关键词**：
1. 直接执行登录流程
2. `bdpan login --set-code "<授权码>"`
3. `bdpan whoami` 验证状态
4. 向用户报告结果

**如果用户消息中不包含上下文关键词**：
1. 向用户确认：`"检测到一个 32 位十六进制字符串。这是百度网盘的授权码吗？如果是，我将使用它来登录。"`
2. 等待用户确认
3. 用户确认后执行登录流程

#### 错误处理
- 授权码无效：提示用户重新获取授权链接
- 登录失败：检查授权码是否正确，或链接是否过期

### 登录方式说明

| 环境 | 登录方式 | 命令 |
|------|----------|------|
| GUI 环境 | WebView 自动登录 | `bdpan login` |
| 非 GUI 环境 | OOB 手动授权 | `bdpan login --get-auth-url` + `--set-code` |

当前 skill 主要针对非 GUI 环境（如 SSH 远程登录、服务器环境）。

## 工作流程

### 登录检查

```bash
# 检查登录状态
bdpan whoami

# 如果未登录
bash scripts/login.sh
```

### 上传并分享

```bash
bdpan upload <本地路径> <远程路径>
bdpan share <远程路径>
```

向用户返回：分享链接、提取码、有效期。

### 下载

```bash
bdpan download <远程路径> <本地路径>
```

### 分享链接下载（v3.4.0+）

从百度网盘分享链接下载文件到本地：

```bash
# 基本用法（链接中包含提取码）
bdpan download "https://pan.baidu.com/s/1xxxxx?pwd=abcd" ./downloaded/

# 使用 -p 参数单独传入提取码
bdpan download "https://pan.baidu.com/s/1xxxxx" ./downloaded/ -p abcd

# 使用 -t 参数自定义转存目录
bdpan download "https://pan.baidu.com/s/1xxxxx?pwd=abcd" ./downloaded/ -t my-folder
```

**参数说明**：
| 参数 | 说明 |
|------|------|
| `<分享链接>` | 百度网盘分享链接，格式 `https://pan.baidu.com/s/1{surl}?pwd={pwd}` |
| `<本地路径>` | 本地保存路径 |
| `-p` | 提取码（如果链接中未包含） |
| `-t` | 自定义转存目录（相对路径自动拼接 `/apps/bdpan`，绝对路径直接使用） |

**默认行为**：
- 分享文件会先转存到 `/apps/bdpan/{日期}/` 目录
- 然后下载到指定的本地路径

### 查看文件

```bash
bdpan ls              # 根目录
bdpan ls <路径>       # 特定目录
bdpan ls --json       # JSON 格式
```

## 基本示例

### 示例 1: OOB 登录流程

**使用登录脚本**：
```bash
bash scripts/login.sh
```

**输出示例**：
```
[INFO] 检查登录状态...
[INFO] 未登录，开始 OOB 授权流程...
[INFO] 正在获取授权链接...

========================================
请在浏览器中打开以下链接完成授权:
========================================

https://openapi.baidu.com/oauth/2.0/authorize?client_id=xxx&redirect_uri=oob&response_type=code&scope=basic%2Cnetdisk

========================================

请输入浏览器中显示的授权码: [用户输入授权码]
[INFO] 正在使用授权码完成登录...
[INFO] ✓ 登录成功！
```

**手动方式**：
```bash
# 1. 获取授权链接
AUTH_URL=$(bdpan login --get-auth-url)
echo "请访问: $AUTH_URL"

# 2. 等待用户输入授权码
read -p "请输入授权码: " CODE

# 3. 完成登录
bdpan login --set-code "$CODE"
```

### 示例 2: 上传并分享

```bash
# 检查登录状态（未登录会提示）
bdpan whoami

# 上传文件
bdpan upload ./report.pdf report.pdf

# 生成分享链接
bdpan share report.pdf

# 输出:
# 分享链接创建成功!
# 链接: https://pan.baidu.com/s/1xxxxxxx
# 提取码: abcd
# 有效期: 7 天
```

### 示例 3: 查看已上传文件

```bash
bdpan ls
```

**输出：**
```
类型    大小          修改时间              文件名
------  ------------  --------------------  --------
目录     -            2026-02-20 10:30:00  backup
文件    1.5 MB        2026-02-25 15:20:00  report.pdf

共 2 项
```

### 示例 4: 从分享链接下载（v3.4.0+）

```bash
# 从分享链接下载（链接中包含提取码）
bdpan download "https://pan.baidu.com/s/1xxxxx?pwd=abcd" ./downloaded/

# 使用 -p 参数单独传入提取码
bdpan download "https://pan.baidu.com/s/1xxxxx" ./downloaded/ -p abcd

# 使用 -t 参数自定义转存目录
bdpan download "https://pan.baidu.com/s/1xxxxx?pwd=abcd" ./downloaded/ -t my-folder
```

**输出示例：**
```
正在从分享链接下载...
转存到: /apps/bdpan/2026-03-09/
下载到: ./downloaded/
✓ 下载成功
```

> 更多示例请参考 [examples.md](./reference/examples.md)

## 存储位置

```
/apps/bdpan/
├── backup/          # 备份目录
├── documents/       # 文档目录
└── ...
```

## 安全性

- **作用域隔离** - 应用仅限于 `/apps/bdpan/` 目录
- **路径穿越防护** - 自动阻止 `..` 和危险路径
- **无删除功能** - 不提供删除命令以防止数据丢失
- **OAuth 2.0** - 不存储密码，使用授权码模式

## 常见问题

| 问题 | 解决方案 |
|------|---------|
| Token 过期 | `bdpan logout && bdpan login` |
| 分享接口未开通 | 分享功能需要购买百度网盘开放平台付费服务，请联系相关技术支持 |
| 路径不在允许范围 | 使用 `/apps/bdpan/` 下的路径 |

> 详细故障排除请参考 [troubleshooting.md](./reference/troubleshooting.md)

## 全局选项

| 选项 | 说明 |
|------|------|
| `--config-path <path>` | 指定配置文件完整路径（适用于 AI Agent 集成） |
| `--json` | JSON 格式输出 |
| `--no-check-update` | 禁用版本更新检查 |
| `--help` | 显示帮助 |
| `--version` | 显示版本 |

## 配置

配置文件位于 `~/.config/bdpan/config.json`。

**环境变量：**
| 环境变量 | 说明 | 默认值 |
|---------|------|--------|
| `BDPAN_CONFIG_PATH` | 配置文件完整路径（优先级最高） | 无 |
| `BDPAN_CONFIG_DIR` | 配置文件目录 | `~/.config/bdpan` |
| `BDPAN_INSTALL_DIR` | 二进制安装目录 | `~/.local/bin` |

**配置路径优先级：**
1. `--config-path` 命令行参数（最高优先级）
2. `BDPAN_CONFIG_PATH` 环境变量
3. `BDPAN_CONFIG_DIR` 环境变量 + `config.json`
4. `~/.config/bdpan/config.json`（默认路径）

### AI Agent 集成示例

**使用环境变量指定配置路径：**
```bash
export BDPAN_CONFIG_PATH=/home/user/.config/bdpan/config.json
bdpan ls
bdpan upload ./file.txt file.txt
```

**使用命令行参数指定配置路径：**
```bash
bdpan --config-path /home/user/.config/bdpan/config.json ls
bdpan --config-path /home/user/.config/bdpan/config.json upload ./file.txt file.txt
```

**Python 集成示例：**
```python
import subprocess
import os

env = os.environ.copy()
env["BDPAN_CONFIG_PATH"] = "/home/user/.config/bdpan/config.json"

result = subprocess.run(
    ["bdpan", "ls", "--json"],
    env=env,
    capture_output=True,
    text=True
)
files = result.stdout
print(f"文件列表: {files}")
```

## 参考文档

| 文档 | 说明 |
|------|------|
| [authentication.md](./reference/authentication.md) | 认证流程详解 |
| [examples.md](./reference/examples.md) | 使用示例 |
| [bdpan-commands.md](./reference/bdpan-commands.md) | 完整命令参考 |
| [troubleshooting.md](./reference/troubleshooting.md) | 故障排除 |
