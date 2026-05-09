---
name: auto-knowledge-uploader
description: 自动化文档上传到如流知识库。支持智能目录管理、批量上传、自动分类、版本控制和结果通知。触发词:上传文档/发布文档/保存到知识库/自动上传/文档归档/知识库归档。
---

# Auto Knowledge Uploader Skill

自动化文档上传到如流知识库的智能工具，专注于简化文档归档流程，提供稳定可靠的上传体验。

## 🎯 核心特性

- **一键上传**: 简单的命令即可完成文档上传
- **智能目录**: 自动创建和管理目录结构，支持自定义目录名
- **结果反馈**: 上传成功后返回文档链接和详细信息
- **错误处理**: 完善的异常捕获和错误提示
- **批量支持**: 支持批量上传多个文档
- **版本控制**: 自动记录上传历史

## 📋 快速开始

### 基本使用

```bash
# 上传单个文档到根目录
cd ~/.openclaw/skills/auto-knowledge-uploader
python3 uploader.py "文档标题" /path/to/document.md

# 上传到指定目录（自动创建）
python3 uploader.py "文档标题" /path/to/document.md --parent-dir "技术文档"

# 上传到自定义目录（支持多级目录）
python3 uploader.py "文档标题" /path/to/document.md --parent-dir "我的项目/子目录"

# 批量上传到指定目录
python3 uploader.py --batch /path/to/directory --parent-dir "技术文档"
```

### 在 OpenClaw 中使用

当用户要求上传文档时，Agent 应：

1. **确认文档信息**: 确认文档标题、内容和目标目录
2. **执行上传**: 使用 `uploader.py` 上传文档，目录不存在时自动创建
3. **返回结果**: 向用户返回上传状态和文档链接

**示例流程**:

```bash
# 用户: "把这个文档上传到我的知识库，放到技术文档目录"

# Agent 执行:
cd ~/.openclaw/skills/auto-knowledge-uploader
python3 uploader.py "Agent技术架构" /workspace/doc.md --parent-dir "技术文档"

# Agent 返回:
# ✅ 文档上传成功
# 📂 目录: 技术文档（已自动创建）
# 🔗 链接: https://ku.baidu-int.com/knowledge/xxx/yyy/zzz
```

**更多示例**:

```bash
# 用户: "生成的文档放到XX目录，没有就新建"

# Agent 执行:
python3 uploader.py "文档标题" /path/to/document.md --parent-dir "XX"

# 返回:
# ✅ 文档上传成功
# 📂 目录: XX（已自动创建）
# 🔗 链接: https://ku.baidu-int.com/knowledge/xxx/yyy/zzz
```

## 🔧 功能详解

### 1. 单文档上传

上传单个文档到知识库，支持指定目标目录。

**参数**:
- `title`: 文档标题（必需）
- `file_path`: 文档路径（必需）
- `--parent-dir`: 父目录名称（可选，默认根目录）
- `--repo-id`: 知识库ID（可选，默认个人知识库）

**示例**:
```bash
# 上传到根目录
python3 uploader.py "技术文档" /workspace/tech.md

# 上传到指定目录（自动创建）
python3 uploader.py "技术文档" /workspace/tech.md --parent-dir "技术文档"

# 上传到多级目录
python3 uploader.py "技术文档" /workspace/tech.md --parent-dir "我的项目/技术文档"
```

**返回结果**:
```
✅ 文档上传成功
📄 标题: 技术文档
📂 目录: 技术文档（已自动创建）
🔗 链接: https://ku.baidu-int.com/knowledge/xxx/yyy/zzz
🆔 文档ID: zzz
```

### 2. 批量上传

上传整个目录下的所有 Markdown 文档。

**参数**:
- `--batch`: 批量模式
- `directory`: 目录路径
- `--prefix`: 文档标题前缀（可选）
- `--parent-dir`: 目标目录（可选）

**示例**:
```bash
# 批量上传到根目录
python3 uploader.py --batch /workspace/docs --prefix "技术文档-"

# 批量上传到指定目录
python3 uploader.py --batch /workspace/docs --prefix "技术文档-" --parent-dir "技术文档"
```

**返回结果**:
```
📦 批量上传完成
✅ 成功: 5 个文档
❌ 失败: 0 个文档

上传列表:
1. ✅ 技术文档-架构设计
   🔗 https://ku.baidu-int.com/knowledge/xxx/yyy/doc1
2. ✅ 技术文档-API文档
   🔗 https://ku.baidu-int.com/knowledge/xxx/yyy/doc2
...
```

### 3. 目录管理

自动创建和管理目录结构。

**创建目录**:
```bash
python3 uploader.py --create-dir "新目录"
```

**查询目录**:
```bash
python3 uploader.py --list-dirs
```

### 4. 上传历史

查看最近的上传记录。

```bash
python3 uploader.py --history
```

**输出示例**:
```
📅 上传历史 (最近10条)

2026-03-06 20:50:43 | ✅ | Agent技术架构 | 技术文档
2026-03-06 20:45:12 | ✅ | API文档 | AI-e
2026-03-06 20:30:05 | ❌ | 测试文档 | 根目录 (错误: 内容为空)
...
```

## 📊 返回结果格式

### 成功上传

```
✅ 文档上传成功
📄 标题: [文档标题]
📂 目录: [目录名称]（已自动创建）
🔗 链接: https://ku.baidu-int.com/knowledge/xxx/yyy/zzz
🆔 文档ID: zzz
```

### 上传失败

```
❌ 文档上传失败
📄 标题: [文档标题]
❌ 错误: [错误详情]
```

### 批量上传

```
📦 批量上传完成
✅ 成功: [数量] 个文档
❌ 失败: [数量] 个文档

成功列表:
1. ✅ [文档1]
   🔗 [链接1]
2. ✅ [文档2]
   🔗 [链接2]

失败列表:
1. ❌ [文档3]
   ❌ [错误信息]
```

## ⚙️ 配置说明

### 配置文件

位置: `scripts/config.yaml`

```yaml
# 默认配置
defaults:
  # 默认父目录（不指定时使用，留空表示根目录）
  default_parent_dir: ""

  # 是否自动创建父目录
  auto_create_parent: true

  # 上传历史记录数
  history_limit: 50

  # 批量上传并发数
  batch_concurrency: 3

# 认证配置
auth:
  # 优先使用个人 Token
  use_token: true

  # Token 文件路径
  token_file: "~/.comate/login"

  # 数字员工认证（降级方案）
  digital_auth:
    ak: ""
    sk: ""
```

### 环境变量

```bash
# 认证 Token（优先级高于配置文件）
export COMATE_AUTH_TOKEN="your-token"

# 默认知识库ID
export DEFAULT_REPO_ID="your-repo-id"

# 默认父目录（留空表示根目录）
export DEFAULT_PARENT_DIR=""
```

## 🚨 错误处理

### 常见错误及解决方案

| 错误类型 | 错误信息 | 解决方案 |
|---------|---------|---------|
| 认证失败 | Token 无效或过期 | 访问 https://console.cloud.baidu-int.com/onetool/auth-manage/my-services 重新授权 |
| 权限不足 | 无权限访问知识库 | 检查用户权限或切换到有权限的知识库 |
| 目录不存在 | 父目录不存在 | 启用 `auto_create_parent` 自动创建 |
| 文件不存在 | 指定的文件不存在 | 检查文件路径是否正确 |
| 内容为空 | 文档内容为空 | 检查文档内容是否完整 |
| 网络错误 | 连接超时 | 检查网络连接，稍后重试 |

### 错误处理策略

1. **重试机制**: 网络错误自动重试 3 次
2. **降级认证**: Token 失败自动切换到数字员工认证
3. **详细日志**: 记录完整的错误堆栈和上下文
4. **用户友好**: 返回清晰的错误提示和解决建议

## 📝 Agent 使用指南

### 标准流程

当用户要求上传文档时，Agent 应遵循以下流程：

1. **确认需求**
   - 文档标题
   - 文档内容/路径
   - 目标目录（可选，用户可自定义）

2. **准备文档**
   - 确保文档格式正确（Markdown）
   - 检查内容完整性
   - 生成合适的标题

3. **执行上传**
   - 使用 `uploader.py` 上传
   - 目录不存在时自动创建
   - 捕获并处理异常
   - 记录上传历史

4. **返回结果**
   - 成功：返回链接和详细信息
   - 失败：返回错误原因和解决建议

### 示例对话

**场景 1: 简单上传到根目录**

```
用户: 把这个文档上传到我的知识库

Agent: 好的，我来上传这个文档到根目录。

[执行上传]

Agent: ✅ 文档上传成功
📄 标题: Agent技术架构
🔗 链接: https://ku.baidu-int.com/knowledge/xxx/yyy/zzz
```

**场景 2: 上传到自定义目录**

```
用户: 生成的文档放到技术文档目录，没有就新建

Agent: 好的，我来上传到技术文档目录，目录不存在会自动创建。

[执行上传]

Agent: ✅ 文档上传成功
📄 标题: Agent技术架构
📂 目录: 技术文档（已自动创建）
🔗 链接: https://ku.baidu-int.com/knowledge/xxx/yyy/zzz
```

**场景 3: 上传到多级目录**

```
用户: 上传到我的项目/技术文档目录

Agent: 好的，我来上传到我的项目/技术文档目录，多级目录会自动创建。

[执行上传]

Agent: ✅ 文档上传成功
📄 标题: Agent技术架构
📂 目录: 我的项目/技术文档（已自动创建）
🔗 链接: https://ku.baidu-int.com/knowledge/xxx/yyy/zzz
```

**场景 4: 批量上传**

```
用户: 把 docs 目录下的所有文档都上传到技术文档目录

Agent: 好的，我来批量上传 docs 目录下的文档到技术文档目录。

[执行批量上传]

Agent: 📦 批量上传完成
✅ 成功: 5 个文档
❌ 失败: 0 个文档

上传列表:
1. ✅ 架构设计
   🔗 https://ku.baidu-int.com/knowledge/xxx/yyy/doc1
2. ✅ API文档
   🔗 https://ku.baidu-int.com/knowledge/xxx/yyy/doc2
...
```

## ⚡ 性能优化

- **并发上传**: 批量上传支持并发（默认 3 个）
- **缓存机制**: 缓存用户信息和知识库列表
- **连接池**: 复用 HTTP 连接
- **压缩传输**: 自动压缩大文件

## 🔒 安全性

- **Token 加密**: Token 存储在加密的配置文件中
- **权限检查**: 上传前验证用户权限
- **内容过滤**: 自动过滤敏感信息
- **审计日志**: 记录所有上传操作

## 📚 相关文档

- [ku-doc-manage Skill](../ku-doc-manage/SKILL.md) - 底层知识库 API
- [如流知识库文档](https://ku.baidu-int.com/help) - 官方文档

## 🔄 版本历史

### v1.1.0 (2026-03-06)
- ✅ 支持自定义目录名，不再硬编码"AI-e"
- ✅ 目录不存在时自动创建
- ✅ 支持多级目录结构
- ✅ 优化文档说明和示例

### v1.0.0 (2026-03-06)
- ✅ 初始版本
- ✅ 单文档上传
- ✅ 批量上传
- ✅ 目录管理
- ✅ 上传历史
- ✅ 完善的错误处理

## 🤝 贡献

欢迎提交 Issue 和 Pull Request 来改进这个 Skill！

## 📮 反馈

遇到问题或有建议？请通过以下方式反馈：

- 提交 Issue
- 联系维护者
- 在 OpenClaw 社区讨论
