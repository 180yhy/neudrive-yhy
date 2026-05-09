# nd_storage - 本地文件存储分享工具

> 基于 bdpan CLI 的文件上传与分享 Skill

## 简介

nd_storage 是一个 Claude Code Skill，用于将本地文件或文件夹上传到百度网盘并自动生成分享链接。它封装了 bdpan CLI 的核心功能，提供简洁的工作流程。

## 功能特性

- ✅ **文件上传** - 支持单文件上传到百度网盘
- ✅ **文件夹上传** - 递归上传整个文件夹结构
- ✅ **分享链接** - 自动创建 7 天有效期的分享链接
- ✅ **文件列表** - 查看云端已上传的文件
- ✅ **JSON 输出** - 所有命令支持 JSON 格式输出

## 安装

### 前置条件

1. **安装 bdpan CLI**

```bash
tmpdir=$(mktemp -d) && cd "$tmpdir" && wget -O - --no-check-certificate --header "IREPO-TOKEN:f566c796-2a71-4adb-b96d-bc5f93d99acc" "https://irepo.baidu-int.com/rest/prod/v3/baidu/netdisk/nd-ai-bdpan/releases/1.0.1.1/files" | tar -zxf - && sh output/install.sh && cd - > /dev/null && rm -rf "$tmpdir"
```

2. **完成登录认证**

```bash
bdpan login
```

浏览器会自动打开授权页面，完成授权后 Token 会自动保存。

3. **验证安装**

```bash
bdpan whoami
```

### 安装 Skill

Skill 已位于项目的 `skills/nd_storage/` 目录下，Claude Code 会自动识别。

## 快速开始

### 上传并分享文件

只需对 Claude 说：

```
帮我上传并分享 ./report.pdf
```

Claude 会自动：
1. 执行 `bdpan upload ./report.pdf report.pdf`
2. 执行 `bdpan share report.pdf`
3. 返回分享链接和提取码

**预期输出：**
```
上传并分享成功！
链接: https://pan.baidu.com/s/1xxxxxxx
提取码: abcd
有效期: 7 天
```

### 上传并分享文件夹

```
把 ./project 文件夹上传并分享
```

**预期输出：**
```
文件夹上传并分享成功！
链接: https://pan.baidu.com/s/1xxxxxxx
提取码: efgh
有效期: 7 天
```

### 查看已上传文件

```
查看我上传了哪些文件
```

**预期输出：**
```
类型    大小          修改时间              文件名
------  ------------  --------------------  --------
目录     -            2026-02-20 10:30:00  backup
文件    1.5 MB        2026-02-25 15:20:00  report.pdf
文件    256 KB        2026-02-24 09:15:00  config.yaml

共 3 项
```

## 使用场景

### 场景 1: 分享项目备份

```
用户: 帮我把 ./project-backup 压缩并分享
AI: [执行压缩命令]
    [执行 bdpan upload ./project-backup.zip backup/project-backup.zip]
    [执行 bdpan share backup/project-backup.zip]

    已压缩并上传分享！
    链接: https://pan.baidu.com/s/1xxxxxxx
    提取码: abcd
    有效期: 7 天
```

### 场景 2: 上传到指定目录

```
用户: 上传 ./data.tar.gz 到 backup 目录并分享
AI: [执行 bdpan upload ./data.tar.gz backup/data.tar.gz]
    [执行 bdpan share backup/data.tar.gz]

    上传并分享成功！
    链接: https://pan.baidu.com/s/1xxxxxxx
    提取码: ijkl
    有效期: 7 天
```

### 场景 3: 分享配置文件

```
用户: 分享我的配置文件 config.yaml
AI: [执行 bdpan upload ./config.yaml config.yaml]
    [执行 bdpan share config.yaml]

    上传并分享成功！
    链接: https://pan.baidu.com/s/1xxxxxxx
    提取码: mnop
    有效期: 7 天
```

## 命令参考

### upload - 上传文件

| 参数 | 说明 |
|------|------|
| `local` | 本地文件或文件夹路径 |
| `remote` | 网盘目标路径（相对于 `/apps/bdpan/`） |

**示例：**
```bash
bdpan upload ./report.pdf report.pdf
bdpan upload ./project/ project/
bdpan upload ./data.tar.gz backup/data.tar.gz
```

**注意事项：**
- 大文件上传超时时间为 30 分钟
- 文件夹上传会递归处理所有子目录
- 目标路径不存在时会自动创建

### share - 创建分享链接

| 参数 | 说明 |
|------|------|
| `path` | 要分享的文件或文件夹路径 |

**示例：**
```bash
bdpan share report.pdf
bdpan share project
bdpan share --json report.pdf
```

**注意事项：**
- 分享链接有效期为 7 天
- 此接口为百度网盘付费接口，需在开放平台购买服务
- 支持文件和文件夹分享

### ls - 查看文件列表

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `path` | 要查看的目录路径 | 根目录 |

| 选项 | 说明 |
|------|------|
| `--json` | 以 JSON 格式输出 |

**示例：**
```bash
bdpan ls
bdpan ls backup
bdpan ls --json
```

## 存储位置

所有上传的文件存储在百度网盘的应用目录：

```
/apps/bdpan/
├── backup/          # 备份目录
├── documents/       # 文档目录
├── project/         # 项目目录
└── ...
```

## 安全说明

| 安全特性 | 说明 |
|---------|------|
| **作用域隔离** | 应用仅限 `/apps/bdpan` 目录，无法访问用户其他文件 |
| **路径穿越防护** | 自动检测并阻止 `..` 等危险路径 |
| **操作限制** | 不提供删除命令，防止数据丢失 |
| **OAuth 2.0** | 不存储密码，使用授权码模式认证 |

## 故障排除

### Token 过期

**症状：** 提示 "Token 过期" 或 "未授权"

**解决方案：**
```bash
bdpan logout
bdpan login
```

### 分享接口未开通

**症状：** 提示 "分享接口为付费接口"

**解决方案：** 前往 [百度网盘开放平台](https://pan.baidu.com/union/doc/) 购买服务

### 路径不在允许范围

**症状：** 提示 "路径不在允许范围内"

**解决方案：** 确保操作的路径在 `/apps/bdpan/` 目录下

```bash
# 错误：试图访问根目录
bdpan ls /my-documents

# 正确：访问应用目录下
bdpan ls my-documents
```

### 浏览器未自动打开

**症状：** 登录时浏览器未自动打开

**解决方案：**
1. 手动复制控制台输出的授权链接
2. 在浏览器中打开并完成授权
3. 如回调模式超时，工具会自动切换到手动输入模式

## 常见问题

### Q: 支持哪些操作系统？

A: 支持 macOS、Linux 和 Windows。

### Q: 文件上传有大小限制吗？

A: 限制取决于百度网盘服务端。工具本身的超时设置为 30 分钟。

### Q: 分享链接可以永久有效吗？

A: 当前默认 7 天有效期。如需长期分享，可在链接过期后重新分享。

### Q: 如何在脚本中使用？

A: 使用 `--json` 标志输出 JSON 格式：

```bash
# 获取所有文件名
bdpan ls --json | jq -r '.[].Name'

# 检查文件是否存在
bdpan ls --json | jq -e '.[] | select(.Name == "target.txt")'
```

### Q: 为什么不能删除文件？

A: 出于安全考虑，暂不提供删除命令，防止误操作导致数据丢失。

## 架构设计

```
┌─────────────────────────────────────────────────────────────┐
│                      Claude Code                             │
│  ┌─────────────────────────────────────────────────────┐    │
│  │              nd_storage Skill                        │    │
│  │  - 解析用户意图                                       │    │
│  │  - 生成 bdpan 命令                                    │    │
│  │  - 格式化输出结果                                     │    │
│  └──────────────────────┬──────────────────────────────┘    │
└─────────────────────────┼───────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                      bdpan CLI                               │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │
│  │   upload     │  │    share     │  │     ls       │      │
│  └──────────────┘  └──────────────┘  └──────────────┘      │
└─────────────────────────┬───────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                  百度网盘 API                                │
│                                                              │
│  存储位置: /apps/bdpan/                                      │
└─────────────────────────────────────────────────────────────┘
```

## 相关链接

- [bdpan CLI 主项目](../../README.md)
- [bdpan 命令参考](./reference/bdpan-commands.md)
- [project-memory Skill](../project-memory/SKILL.md)

## 更新日志

### v1.0.0 (2026-02-27)

- 初始版本
- 支持文件/文件夹上传
- 支持自动生成分享链接
- 支持查看文件列表

## 许可证

[MIT License](../../LICENSE)
