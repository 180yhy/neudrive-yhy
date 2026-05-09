# AI PPT APAAS 接口参考

## 接口概览

所有接口基于百度网盘 APAAS 平台，使用 `spacetoken` + `appid` 认证。

**Base URL:** `https://pan.baidu.com/apaas/v1/aippt`

**认证参数（Query）：**
- `spacetoken` — JWT 格式的平台凭据
- `appid` — 应用 ID

**必需 Header：**
```
User-Agent: pan.baidu.com
Content-Type: application/json
```

---

### 1. 获取 PPT 模板

| 属性 | 值 |
|------|------|
| 路径 | `POST /apaas/v1/aippt/Getppttheme` |
| 计费 | 免费 |

**请求参数（Query，可选）：**

| 参数 | 类型 | 说明 |
|------|------|------|
| `style_name_list` | string | 风格名称，逗号分隔 |
| `color_list` | string | 颜色列表，逗号分隔 |

**响应字段：**

| 字段 | 类型 | 说明 |
|------|------|------|
| `data.ppt_themes` | [object] | 模板列表 |
| `data.ppt_themes[].tpl_id` | integer | 模板 ID（生成 PPT 时使用） |
| `data.ppt_themes[].style_id` | integer | 风格 ID |
| `data.ppt_themes[].style_list` | [string] | 风格名称列表 |
| `data.ppt_themes[].color_list` | [string] | 颜色列表 |
| `data.ppt_themes[].main_img_url` | string | 模板预览图 URL |

---

### 2. 生成 PPT 大纲

| 属性 | 值 |
|------|------|
| 路径 | `POST /apaas/v1/aippt/generateoutline` |
| 计费 | 免费 |
| 响应类型 | SSE（Server-Sent Events）流式 |

**请求参数（JSON Body）：**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `query` | string | **是** | PPT 主题/关键词 |
| `resource_url` | string | 否 | 参考资源 URL（PPT/PDF/图片） |
| `page_range` | string | 否 | 页数范围（如 `"1-10"`） |
| `layout` | string | 否 | `"1"` 极简模式 / `"2"` 专业模式 |
| `language_option` | string | 否 | 语言（如 `"zh"`） |
| `gen_mode` | integer | 否 | `1` 智能润色 / `2` 严格依从 |
| `enable_deep_think` | boolean | 否 | 是否启用深度思考 |

**SSE 响应格式：**

每条 `data:` 行为一个 JSON 对象：

```json
{
  "chat_id": 282291390700409,
  "query_id": 316007147200409,
  "errno": 0,
  "is_end": false,
  "title": "北京旅行攻略",
  "outline": "  * 经典景点介绍\n",
  "reasoning_content": "...",
  "query": "原始query"
}
```

**SSE 解析规则：**
- `outline` 是增量片段，需拼接所有非空值得到完整大纲
- `title` 取最后一个非空值
- `chat_id` 和 `query_id` 需保存，后续步骤使用
- `is_end=true` 表示流结束

---

### 3. 大纲生成 PPT

| 属性 | 值 |
|------|------|
| 路径 | `POST /apaas/v1/aippt/generatepptbyoutline` |
| 计费 | **收费** |
| 响应类型 | SSE（Server-Sent Events）流式 |

**请求参数（JSON Body）：**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `query` | string | **是** | 原始主题关键词 |
| `title` | string | **是** | 步骤 2 返回的标题 |
| `outline` | string | **是** | 步骤 2 拼接的完整大纲 |
| `tpl_id` | integer | **是** | 模板 ID（步骤 1 获取） |
| `chat_id` | integer | **是** | 步骤 2 返回的 chat_id |
| `query_id` | integer | **是** | 步骤 2 返回的 query_id |

**SSE 响应格式：**

```json
{
  "chat_id": 282291390700409,
  "query_id": 316007147200409,
  "errno": 0,
  "is_end": false,
  "page_count": 27,
  "bd_ppt_json": "[{...slide data...}]"
}
```

- `bd_ppt_json` 包含幻灯片 JSON 数据（百度内部格式）
- `page_count` 为总页数
- 最后一条 `is_end=true` 且 `bd_ppt_json` 为空

---

## 错误码

| errno | 说明 |
|-------|------|
| 0 | 成功 |
| 5820001 | 必填参数缺失（Query/Title 不能为空） |
| -6 | 身份验证失败 |
| 20012 | 调用频率/次数超限 |
| 20013 | 权限不足 |

## 文档链接

| 内容 | URL |
|------|-----|
| AI PPT 接口说明 | https://pan.baidu.com/union/doc/Rmef7u4tj |
| 获取 PPT 模板 | https://pan.baidu.com/union/doc/imjtmy8al |
| PPT 大纲生成 | https://pan.baidu.com/union/doc/amjz4qcbo |
| 开发者入口 | https://pan.baidu.com/apaastobui/developer |
