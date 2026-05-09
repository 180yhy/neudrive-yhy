# 如流知识库API参考

本文档提供ku-doc-manage技能的API快速参考，用于auto-knowledge-uploader技能。

## 核心API列表

### 1. query_user_info - 查询用户信息

获取用户的个人信息，包括个人知识库ID。

**方法签名：**
```python
client.query_user_info(username)
```

**参数：**
- `username` (str): 用户名（邮箱前缀）

**返回示例：**
```json
{
  "code": 200,
  "data": {
    "username": "zhangsan",
    "personal_repo_guid": "E3d4LRExEl",
    "display_name": "张三"
  }
}
```

**使用场景：**
- 获取个人知识库ID
- 验证用户身份

---

### 2. query_repo - 查询知识库文档列表

分页查询指定知识库中的文档列表。

**方法签名：**
```python
client.query_repo(repo_id, page_num=1, page_size=10)
```

**参数：**
- `repo_id` (str): 知识库ID
- `page_num` (int): 页码，默认1
- `page_size` (int): 每页数量，默认10

**返回示例：**
```json
{
  "code": 200,
  "data": {
    "doc_list": [
      {
        "doc_id": "AseK3nnVbJTu1J",
        "title": "示例文档",
        "doc_type": "doc",
        "creator_username": "zhangsan"
      }
    ],
    "total": 100
  }
}
```

**使用场景：**
- 查找目录是否存在
- 获取目录ID
- 浏览知识库内容

---

### 3. create_doc - 创建文档

在指定知识库中创建新文档。

**方法签名：**
```python
client.create_doc(
    repository_guid,
    title,
    content,
    creator_username,
    doc_type="doc"
)
```

**参数：**
- `repository_guid` (str): 目标知识库ID
- `title` (str): 文档标题
- `content` (str): 文档内容
- `creator_username` (str): 创建者用户名
- `doc_type` (str): 文档类型，默认"doc"，目录可能使用"folder"

**返回示例：**
```json
{
  "code": 200,
  "data": {
    "doc_id": "WKoT7ltTnjU1oW",
    "doc_url": "https://ku.baidu-int.com/knowledge/..."
  }
}
```

**使用场景：**
- 上传新文档
- 创建新目录

---

## URL结构说明

### 知识库URL格式

**文档页面：**
```
https://ku.baidu-int.com/knowledge/{path1}/{path2}/{repo_id}/{doc_id}
```

**知识库首页：**
```
https://ku.baidu-int.com/knowledge/{path1}/{path2}/{repo_id}/
```

**提取规则：**
- 文档ID：最后一个斜杠后的字符串
- 知识库ID：倒数第二个斜杠后的字符串

**示例：**
```
URL: https://ku.baidu-int.com/knowledge/A/B/C/D
- 知识库ID: C
- 文档ID: D
```

---

## 认证方式

### 1. 个人身份认证（推荐）

**Token获取：**
访问 https://console.cloud.baidu-int.com/onetool/auth-manage/my-services

**设置方式：**
```bash
export COMATE_AUTH_TOKEN="your-token-here"
```

**自动读取：**
Token可从 `~/.comate/login` 文件自动读取

**有效期：** 24小时

---

### 2. 数字员工身份认证（自动降级）

**配置文件：** `scripts/config.yaml`

```yaml
digital_auth:
  ak: "your_access_key"
  sk: "your_secret_key"
```

**切换方式：**
```python
client = KuApiClient(use_digital_auth=True)
```

---

## 错误码说明

| 错误码 | 说明 | 处理建议 |
|--------|------|---------|
| 200 | 成功 | 正常处理 |
| 400 | 参数错误 | 检查请求参数 |
| 401 | 未授权 | Token无效或过期 |
| 403 | 无权限访问 | 检查权限设置 |
| 404 | 资源不存在 | 检查ID是否正确 |
| 500 | 服务器内部错误 | 稍后重试 |
| 60413 | 无权限访问用户 | 检查用户权限 |

---

## 使用示例

### 完整上传流程

```python
from scripts import KuApiClient

# 初始化客户端
client = KuApiClient()

# 获取用户信息
user_info = client.query_user_info("zhangsan")
personal_repo_id = user_info['data']['personal_repo_guid']

# 创建文档
result = client.create_doc(
    repository_guid=personal_repo_id,
    title="我的文档",
    content="# 文档内容\n\n这里是正文...",
    creator_username="zhangsan"
)

if result['code'] == 200:
    doc_id = result['data']['doc_id']
    print(f"文档创建成功，ID: {doc_id}")
```

### 查找目录

```python
# 查询知识库文档列表
result = client.query_repo(repo_id=personal_repo_id, page_num=1, page_size=100)

# 查找特定目录
for doc in result['data']['doc_list']:
    if doc['title'] == 'AI-e' and doc['doc_type'] == 'folder':
        folder_id = doc['doc_id']
        print(f"找到目录，ID: {folder_id}")
        break
```
