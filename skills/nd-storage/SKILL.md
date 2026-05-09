---
name: nd-storage
description: 本地文件云端存储分享工具。上传文件/文件夹到百度网盘并生成分享链接。触发词：上传并分享、存储分享、分享文件。
---

# 本地文件存储分享

将本地文件或文件夹上传到百度网盘，并自动生成分享链接。

## 核心能力

- **文件上传** - 上传本地文件到百度网盘 `/apps/bdpan/` 目录
- **文件夹上传** - 递归上传整个文件夹
- **分享链接** - 自动创建 7 天有效期的分享链接
- **文件列表** - 查看云端已上传的文件

## 前置条件

确保已安装 bdpan CLI 并完成登录认证：

```bash
# 检查认证状态
bdpan whoami

# 如未登录，执行
bdpan login
```

## 工作流程

### 上传并分享文件

当用户请求上传并分享文件时：

**步骤 1：上传文件**

```bash
bdpan upload <local_path> <remote_path>
```

- `<local_path>`: 本地文件或文件夹路径
- `<remote_path>`: 网盘目标路径（相对于 `/apps/bdpan/`）

**步骤 2：创建分享链接**

```bash
bdpan share <remote_path>
```

**步骤 3：返回结果**

向用户展示：
- 分享链接
- 提取码
- 有效期

### 查看已上传文件

```bash
# 查看根目录
bdpan ls

# 查看指定目录
bdpan ls <path>

# JSON 格式输出（便于脚本处理）
bdpan ls --json
```

## 使用示例

### 场景 1: 上传并分享单个文件

```
用户: 帮我上传并分享 ./report.pdf
AI: [执行 bdpan upload ./report.pdf report.pdf]
    [执行 bdpan share report.pdf]

    上传并分享成功！
    链接: https://pan.baidu.com/s/1xxxxxxx
    提取码: abcd
    有效期: 7 天
```

### 场景 2: 上传并分享文件夹

```
用户: 把 ./project 文件夹上传并分享
AI: [执行 bdpan upload ./project/ project/]
    [执行 bdpan share project]

    文件夹上传并分享成功！
    链接: https://pan.baidu.com/s/1xxxxxxx
    提取码: efgh
    有效期: 7 天
```

### 场景 3: 上传到指定目录

```
用户: 上传 ./data.tar.gz 到 backup 目录并分享
AI: [执行 bdpan upload ./data.tar.gz backup/data.tar.gz]
    [执行 bdpan share backup/data.tar.gz]

    上传并分享成功！
    链接: https://pan.baidu.com/s/1xxxxxxx
    提取码: ijkl
    有效期: 7 天
```

### 场景 4: 查看已上传文件

```
用户: 查看我上传了哪些文件
AI: [执行 bdpan ls]

    类型    大小          修改时间              文件名
    ------  ------------  --------------------  --------
    目录     -            2026-02-20 10:30:00  backup
    文件    1.5 MB        2026-02-25 15:20:00  report.pdf
    文件    256 KB        2026-02-24 09:15:00  config.yaml

    共 3 项
```

## 命令参考

### upload - 上传文件

| 参数 | 说明 |
|------|------|
| `local` | 本地文件或文件夹路径 |
| `remote` | 网盘目标路径（相对于 `/apps/bdpan/`） |

**注意事项**：
- 大文件上传超时时间为 30 分钟
- 文件夹上传会递归处理所有子目录
- 目标路径不存在时会自动创建

### share - 创建分享链接

| 参数 | 说明 |
|------|------|
| `path` | 要分享的文件或文件夹路径 |

**注意事项**：
- 分享链接有效期为 7 天
- 此接口为百度网盘付费接口，需在开放平台购买服务
- 支持文件和文件夹分享

### ls - 查看文件列表

| 选项 | 说明 |
|------|------|
| `--json` | 以 JSON 格式输出 |

## 存储位置

所有上传的文件存储在百度网盘的应用目录：

```
/apps/bdpan/
├── backup/          # 备份目录
├── documents/       # 文档目录
└── ...
```

## 安全说明

- **作用域隔离** - 应用仅限 `/apps/bdpan` 目录，无法访问用户其他文件
- **路径穿越防护** - 自动检测并阻止 `..` 等危险路径
- **操作限制** - 不提供删除命令，防止数据丢失

## 错误处理

### Token 过期

```
错误: Token 过期
解决: 执行 bdpan logout && bdpan login 重新登录
```

### 分享接口未开通

```
错误: 分享接口为付费接口
解决: 前往百度网盘开放平台购买服务
```

### 路径不在允许范围

```
错误: 路径不在允许范围内
解决: 确保操作的路径在 /apps/bdpan/ 目录下
```

## 典型工作流

```mermaid
graph LR
    A[用户请求上传分享] --> B[bdpan upload]
    B --> C{上传成功?}
    C -->|是| D[bdpan share]
    C -->|否| E[报错并提示]
    D --> F{分享成功?}
    F -->|是| G[返回链接和提取码]
    F -->|否| E
```

## 资源文件

- [README.md](./README.md): 详细使用手册
- [reference/bdpan-commands.md](./reference/bdpan-commands.md): bdpan CLI 命令快速参考

## 限制

- 分享接口需百度网盘开放平台付费服务
- 分享链接默认 7 天有效期，到期后需重新分享
- 大文件上传可能耗时较长（30 分钟超时）
