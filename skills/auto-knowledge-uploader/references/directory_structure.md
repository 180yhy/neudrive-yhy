# 如流知识库目录结构说明

## 目录层次结构

如流知识库采用树形目录结构，每个目录（知识库）可以包含：
- 文档（doc）
- 子目录（folder）
- 其他资源

### 个人知识库

每个用户都有一个个人知识库，作为根目录。

```
个人知识库 (personal_repo_guid)
├── AI-e/                    # 目录
│   ├── 文档1.md
│   └── 文档2.md
├── 项目文档/                # 目录
│   ├── 方案.md
│   └── 报告.md
└── 根文档.md                # 直接在根目录下的文档
```

## 目录操作流程

### 1. 查找目录

在个人知识库中查找指定名称的目录：

```python
# 查询个人知识库的所有文档
result = client.query_repo(
    repo_id=personal_repo_id,
    page_num=1,
    page_size=100
)

# 遍历查找目录
for doc in result['data']['doc_list']:
    if doc['title'] == dir_name and doc['doc_type'] == 'folder':
        return doc['doc_id']  # 返回目录ID
```

### 2. 创建目录

在指定知识库中创建新目录：

```python
result = client.create_doc(
    repository_guid=parent_repo_id,
    title=dir_name,
    content="",
    creator_username=username,
    doc_type="folder"  # 指定为目录类型
)

dir_id = result['data']['doc_id']
```

### 3. 上传到目录

将文档上传到指定目录：

```python
result = client.create_doc(
    repository_guid=dir_id,  # 使用目录ID作为目标
    title=doc_title,
    content=doc_content,
    creator_username=username
)
```

## 目录命名规范

### 推荐命名方式

1. **中文命名**：使用有意义的中文词汇
   - ✅ AI-e
   - ✅ 项目文档
   - ✅ 周报

2. **英文命名**：使用英文单词或缩写
   - ✅ AI-Projects
   - ✅ Weekly-Reports
   - ✅ Documentation

3. **混合命名**：中英文结合
   - ✅ AI-项目
   - ✅ Tech-文档

### 禁止使用的字符

避免在目录名中使用以下特殊字符：
- `/` (斜杠)
- `\` (反斜杠)
- `:` (冒号)
- `*` (星号)
- `?` (问号)
- `"` (双引号)
- `<` (小于号)
- `>` (大于号)
- `|` (竖线)

### 长度限制

- 建议目录名长度：2-50字符
- 过长的目录名会影响显示和访问

## 目录权限说明

### 公开范围

目录的公开范围决定了谁可以访问：

| 范围 | 说明 |
|------|------|
| 私有 | 仅创建者可见 |
| 团队 | 指定团队成员可见 |
| 公开 | 所有人可见 |

### 权限角色

| 角色 | 可读 | 可编辑 | 可管理 |
|------|------|--------|--------|
| DocReader | ✓ | ✗ | ✗ |
| DocMember | ✓ | ✓ | ✗ |
| DocAdmin | ✓ | ✓ | ✓ |

## 最佳实践

### 1. 目录组织原则

- 按项目分类：每个项目一个目录
- 按时间分类：按年月或季度组织
- 按类型分类：文档、报告、方案等

### 2. 目录层级

- 建议层级深度：不超过3层
- 过深的层级会影响导航效率

### 3. 命名一致性

- 同一类型的目录使用相似的命名风格
- 避免频繁重命名

### 4. 目录描述

- 为重要目录添加描述信息
- 便于其他用户理解目录用途

## 常见场景

### 场景1：上传到现有目录

```python
# 1. 查找目录
dir_id = find_directory(personal_repo_id, "AI-e")

# 2. 上传文档
result = client.create_doc(
    repository_guid=dir_id,
    title="新文档",
    content="...",
    creator_username=username
)
```

### 场景2：创建新目录并上传

```python
# 1. 创建目录
dir_id = create_directory(personal_repo_id, "新项目")

# 2. 上传文档
result = client.create_doc(
    repository_guid=dir_id,
    title="项目方案",
    content="...",
    creator_username=username
)
```

### 场景3：批量上传到同一目录

```python
# 1. 获取或创建目录
dir_id = find_or_create_directory(personal_repo_id, "周报")

# 2. 批量上传
for doc_path in document_paths:
    upload_document(doc_path, target_repo_id=dir_id)
```

## 注意事项

1. **目录ID vs 知识库ID**
   - 目录本身也是一个文档，有doc_id
   - 目录可以作为其他文档的repository_guid

2. **递归查询**
   - query_repo只返回当前层级的内容
   - 需要递归查询才能获取完整目录树

3. **权限检查**
   - 上传前检查是否有目标目录的写入权限
   - 无权限时需要先申请或选择其他目录

4. **重复目录**
   - 同一知识库中可能存在同名目录
   - 建议使用唯一性检查或询问用户选择
