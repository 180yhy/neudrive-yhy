# Auto Knowledge Uploader

自动化文档上传到如流知识库的工具。

## 功能特性

- ✅ 一键上传文档到知识库
- ✅ 支持指定目录上传
- ✅ 批量上传多个文档
- ✅ 自动创建目录
- ✅ 上传历史记录
- ✅ 完善的错误处理
- ✅ 返回文档链接

## 安装依赖

```bash
pip install pyyaml
```

## 快速开始

### 上传单个文档

```bash
cd ~/.openclaw/skills/auto-knowledge-uploader
python3 uploader.py upload "文档标题" /path/to/document.md
```

### 上传到指定目录

```bash
python3 uploader.py upload "文档标题" /path/to/document.md --parent-dir "AI-e"
```

### 批量上传

```bash
python3 uploader.py batch /path/to/directory --parent-dir "技术文档"
```

### 创建目录

```bash
python3 uploader.py create-dir "新目录"
```

### 查看上传历史

```bash
python3 uploader.py history
```

## 配置

配置文件位于 `scripts/config.yaml`，支持以下配置：

```yaml
defaults:
  default_parent_dir: ""      # 默认父目录
  auto_create_parent: true     # 自动创建父目录
  history_limit: 50           # 历史记录数
  batch_concurrency: 3        # 批量上传并发数
```

## 使用示例

### 在 OpenClaw 中使用

```bash
# 用户要求上传文档
cd ~/.openclaw/skills/auto-knowledge-uploader
python3 uploader.py upload "技术文档" /workspace/doc.md --parent-dir "AI-e"

# 返回结果
# ✅ 文档上传成功
# 📄 标题: 技术文档
# 📂 目录: AI-e
# 🔗 链接: https://ku.baidu-int.com/knowledge/xxx/yyy/zzz
```

## 错误处理

工具会自动处理常见错误：

- **认证失败**: 提示重新授权
- **权限不足**: 提示检查权限
- **目录不存在**: 自动创建（如果启用）
- **网络错误**: 自动重试

## 相关文档

- [SKILL.md](./SKILL.md) - 完整使用文档
- [ku-doc-manage](../ku-doc-manage/) - 底层 API 客户端

## 许可证

MIT License
