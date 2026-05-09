# AI PPT 使用示例

## 示例 1：快速生成一份 PPT

用户只需提供主题，自动完成全流程。

```bash
# 1. 获取模板列表
curl -X POST "https://pan.baidu.com/mcpapis/aippt/Getppttheme?access_token=${ACCESS_TOKEN}" \
  -H "User-Agent: pan.baidu.com" \
  -H "Content-Type: application/json"

# 2. 生成大纲（SSE 流式）
curl -X POST "https://pan.baidu.com/mcpapis/aippt/Generateoutline?access_token=${ACCESS_TOKEN}" \
  -H "User-Agent: pan.baidu.com" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "2026年Q1季度工作总结",
    "layout": "2",
    "language_option": "zh",
    "gen_mode": 1
  }'

# 3. 使用大纲生成 PPT（收费接口）
curl -X POST "https://pan.baidu.com/rest/2.0/wenchain/partner/wkoutlinetoppt?access_token=${ACCESS_TOKEN}" \
  -H "User-Agent: pan.baidu.com" \
  -H "Content-Type: application/json" \
  -d '{
    "outline": "<大纲内容>",
    "tpl_id": 1001
  }'
```

---

## 示例 2：按风格筛选模板

```bash
# 筛选简约、商务风格的模板
curl -X POST "https://pan.baidu.com/mcpapis/aippt/Getppttheme?access_token=${ACCESS_TOKEN}&style_name_list=简约,商务" \
  -H "User-Agent: pan.baidu.com" \
  -H "Content-Type: application/json"
```

---

## 示例 3：基于参考文档生成 PPT

使用已有文档（如 PDF）作为参考生成 PPT 大纲：

```bash
curl -X POST "https://pan.baidu.com/mcpapis/aippt/Generateoutline?access_token=${ACCESS_TOKEN}" \
  -H "User-Agent: pan.baidu.com" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "产品发布会",
    "resource_url": "https://example.com/product_spec.pdf",
    "page_range": "1-15",
    "layout": "2",
    "language_option": "zh",
    "gen_mode": 2,
    "enable_deep_think": true
  }'
```

`gen_mode=2` 表示严格依从参考文档内容。

---

## 示例 4：生成演讲稿

为已有 PPT 生成配套演讲稿：

```bash
curl -X POST "https://pan.baidu.com/rest/2.0/wenchain/partner/custompptspeech?access_token=${ACCESS_TOKEN}" \
  -H "User-Agent: pan.baidu.com" \
  -H "Content-Type: application/json" \
  -d '{
    "ppt_content": "<PPT内容>"
  }'
```

---

## 示例 5：多文档参考生成自定义 PPT

适用于需要综合多个文档信息的场景：

```bash
# 1. 多指令生成自定义大纲
curl -X POST "https://pan.baidu.com/rest/2.0/wenchain/partner/custompptoutline?access_token=${ACCESS_TOKEN}" \
  -H "User-Agent: pan.baidu.com" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "年度技术架构演进",
    "resource_url": "https://example.com/arch_doc.pdf",
    "gen_mode": 1
  }'

# 2. 自定义大纲生成 PPT（收费接口）
curl -X POST "https://pan.baidu.com/rest/2.0/wenchain/partner/customoutlinetoppt?access_token=${ACCESS_TOKEN}" \
  -H "User-Agent: pan.baidu.com" \
  -H "Content-Type: application/json" \
  -d '{
    "outline": "<自定义大纲内容>",
    "tpl_id": 1001,
    "gen_mode": 1
  }'
```

---

## 常见使用场景

| 场景 | 推荐流程 | 备注 |
|------|---------|------|
| 快速做 PPT | 获取模板 → 生成大纲 → 生成 PPT | 最常用流程 |
| 基于文档做 PPT | 上传文档 → 带 resource_url 生成大纲 → 生成 PPT | 适合汇报、总结 |
| 只需要大纲 | 生成大纲（免费） | 不产生费用 |
| PPT + 演讲稿 | 完整流程 + 演讲稿生成 | 适合演讲场景 |
| 精美模板 PPT | 按风格筛选模板 → 选择模板 → 生成 | 注重视觉效果 |
