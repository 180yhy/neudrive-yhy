---
name: ku-doc-fetcher-v2
description: "如流知识库文档下载工具。指定知识库链接，下载为 Markdown 文档，自动关联下载图片。完整支持 30+ 种 Morpho JSON 块类型（列表、表格、代码、公式、图片、附件、流程图等），图片对比矩阵自动转为 AI 可读的描述性文本。核心特点：一键抓取、Markdown 转换、图片下载、图片本地化。触发场景：(1) 用户提供知识库链接要求下载文档 (2) 用户说下载知识库文档、知识库转 MD (3) 用户提供 doc_guid 或 URL。"
---

# 知识库文档处理工具

指定如流知识库链接，下载为 Markdown 文档，自动关联下载图片。典型应用场景是作为后续 AI 输入。

## 核心特点

- **一键抓取**：直接指定知识库链接，自动获取文档内容
- **全量块类型转换**：完整支持 30+ 种 Morpho JSON 块类型，包括：
  - 基础类型：title、heading（含 order 编号）、paragraph
  - 列表类型：unordered-list-item（多级缩进）、ordered-list-item（数字/字母交替）、bulleted-list、numbered-list、todo-list-item
  - 引用标注：blockquote、quote、callout（含 emoji）
  - 代码块：code、block-code、inline-code
  - 图片：image（含 caption）、image-gallery（横排图片组）
  - 表格：纯文本 Markdown 表格 / HTML 合并单元格表格 / 图片对比矩阵描述性文本
  - 公式：inline-formula、formula（LaTeX 格式）
  - 富媒体：attachment（附件）、embed（三方嵌入）、diagram（流程图）、mindmap（思维导图）
  - 布局：layout-group、layout-cell（多栏布局扁平化）
  - 结构：card/card-item（扁平化）、table-of-contents、mention（行内链接）、link
- **图片下载**：自动下载内网图片（weiyun.baidu.com）到本地
- **图片本地化**：Markdown 中图片路径自动替换为本地路径
- **图片对比矩阵**：表格中含图片时自动转为带位置信息的描述性文本，AI 可读性更佳

## 快速开始

### 处理单个文档

```bash
python3 ~/.claude/skills/ku-doc-fetcher-v2/scripts/fetch_doc.py <doc_guid>
python3 ~/.claude/skills/ku-doc-fetcher-v2/scripts/fetch_doc.py --url "https://ku.baidu-int.com/knowledge/xxx/DOC_ID"
```

### 指定输出目录

```bash
python3 ~/.claude/skills/ku-doc-fetcher-v2/scripts/fetch_doc.py eIplYaBdVDXA4F -o ./my_docs
```

## 认证方式

支持两种认证方式（自动切换）：

### 个人认证（推荐）

```bash
export COMATE_AUTH_TOKEN="your-token"
```

Token 获取：https://console.cloud.baidu-int.com/onetool/auth-manage/my-services

### 数字员工认证

```bash
export KU_AK="your-ak"
export KU_SK="your-sk"
```

当个人认证失败时，会自动尝试切换到数字员工认证。

## 图片处理

### 图片命名规则

- 图片文件夹：`{doc_id}_images/`
- 图片文件名：`image_{id}.png`（id 为基于 URL 生成的 6 位 hash）

示例：
```
output/
├── eIplYaBdVDXA4F.md
├── eIplYaBdVDXA4F.json
└── eIplYaBdVDXA4F_images/
    ├── image_a1b2c3.png
    ├── image_d4e5f6.jpg
    └── image_789abc.png
```

### Markdown 中的图片引用

**无 API-Key：**
```markdown
**图片 a1b2c3**
- 文件: ./eIplYaBdVDXA4F_images/image_a1b2c3.png
```

**有 API-Key：**
```markdown
**图片 a1b2c3**
- 描述: 这是一个折线图，展示了2024年Q1-Q4的用户增长趋势...
- 文件: ./eIplYaBdVDXA4F_images/image_a1b2c3.png
```

## 图片 OCR 分析（需要 API-Key）

**⚠️ 重要提醒：如需图片 OCR 分析功能，必须提供 LLM API Key**

未配置 `LLM_API_KEY` 时：
- ❌ 无法进行图片 OCR 分析
- ✅ 图片仍会正常下载保存
- ✅ Markdown 文件仍会正常生成

```bash
# 必需：设置 LLM API Key（用于调用 ERNIE-4.5 进行图片 OCR）
export LLM_API_KEY="your-api-key"

# 可选配置
export LLM_API_BASE="https://qianfan.baidubce.com/v2"
export LLM_MODEL="ernie-5.0"
```

### 跳过功能

```bash
# 跳过图片下载
python3 ~/.claude/skills/ku-doc-fetcher-v2/scripts/fetch_doc.py eIplYaBdVDXA4F --no-download

# 跳过图片分析
python3 ~/.claude/skills/ku-doc-fetcher-v2/scripts/fetch_doc.py eIplYaBdVDXA4F --no-analyze-images
```

## CLI 参数

```bash
python fetch_doc.py [doc_guid] [options]

参数:
  doc_guid              文档 GUID

选项:
  --url                 知识库文档完整 URL
  --output-dir, -o      输出目录 (默认: ./output)
  --no-download         不下载图片
  --no-analyze-images   跳过图片分析
  --api-key             LLM API Key (优先级高于环境变量)
  --api-base            LLM API Base URL
  --model               多模态模型名称
```

## 输出文件

```
output/
├── {doc_id}.md            # Markdown 文件
├── {doc_id}.json          # 原始 JSON
└── {doc_id}_images/       # 图片资源
    ├── image_a1b2c3.png
    └── image_d4e5f6.jpg
```

## 环境变量汇总

| 变量 | 用途 | 必需 |
|------|------|------|
| `COMATE_AUTH_TOKEN` | 个人认证 Token | 二选一 |
| `KU_AK` + `KU_SK` | 数字员工认证 | 二选一 |
| `LLM_API_KEY` | 图片分析 API Key | 可选 |
| `LLM_API_BASE` | LLM API 地址 | 可选 |
| `LLM_MODEL` | 多模态模型名称 | 可选 |

## 工作流程

1. **认证**: 使用 COMATE_AUTH_TOKEN 或 KU_AK/KU_SK 认证
2. **获取文档**: 调用知识库 API 获取 JSON
3. **下载图片**: 自动下载所有图片到 `{doc_id}_images/` 目录
4. **图片分析**: （可选）调用多模态 LLM 分析图片内容
5. **转换 Markdown**: 将 JSON 转换为 Markdown，图片 ID 与文件名对应
6. **保存结果**: 保存 MD、JSON 和图片文件
