---
name: dodo-product-workflow
description: Use when managing product requirements lifecycle with Dodo digital employee - detecting new iCafe cards, notifying PM for priority decisions, classifying comments (PRD output vs feedback vs confirmation), auto-notifying stakeholders, and sending scheduled summaries. Triggers when user says "需求管理", "通知PM", "评论分类", "需求汇总", "Dodo工作流", or when new iCafe Feature cards are created.
---

# Dodo 数字员工 · 产研需求工作流

## Overview

基于 Dodo 数字员工平台的产品需求管理自动化工作流。核心原则：**评论驱动，不改变 iCafe 卡片状态**。全流程通过监听事件 + 智能分类 + 精准通知推进。

## Architecture

```
事件层(iCafe服务号如流消息/PM如流回复/Cron) → 决策层(规则引擎+LLM) → 执行层(如流推送/iCafe评论)
```

**关键设计**：不自建 Webhook，直接监听 iCafe 服务号推送到如流的消息作为事件源。

## Core Flow

```dot
digraph dodo_workflow {
    rankdir=TB;
    node [shape=box];

    new_card [label="新建 Feature 卡片"];
    notify_pm [label="Dodo 通知 PM 判断优先级"];
    pm_decide [label="PM 回复 A/B/C" shape=diamond];
    accept [label="评论iCafe'已排入'\n推送prd-agent提示"];
    defer [label="评论iCafe'待排期'\n设置双周提醒"];
    reject [label="评论iCafe'暂不处理'\n通知创建人"];
    prd_output [label="PM 运行 prd-agent\nPRD+原型评论到iCafe"];
    notify_review [label="Dodo 通知 PM+创建人 Review"];
    feedback [label="创建人追加反馈评论" shape=diamond];
    notify_feedback [label="Dodo 通知 PM 处理"];
    pm_modify [label="PM 修改 PRD\n重新评论"];
    confirmed [label="创建人确认\nDodo通知PM可进入下一步"];

    new_card -> notify_pm;
    notify_pm -> pm_decide;
    pm_decide -> accept [label="A.接"];
    pm_decide -> defer [label="B.暂缓"];
    pm_decide -> reject [label="C.不接"];
    accept -> prd_output;
    prd_output -> notify_review;
    notify_review -> feedback;
    feedback -> notify_feedback [label="有意见"];
    feedback -> confirmed [label="确认"];
    notify_feedback -> pm_modify;
    pm_modify -> notify_review [label="循环"];
}
```

## Modules

### 1. New Card Detector

**Trigger**: 监听 iCafe 服务号推送到如流的「新建卡片」消息

**Logic**:
1. Dodo 监听如流中 iCafe 服务号的消息流
2. 解析消息：提取卡片标题、创建人、链接
3. 过滤：只处理 `type == Feature` 的卡片
4. 调用通知分发器，推送如流消息给 PM

**备注**：iCafe 服务号已自动推送新建/评论等事件到如流，Dodo 只需订阅并解析这些消息，无需自建 Webhook。

### 2. Reply Parser

**Trigger**: 如流 message callback (PM replies to Dodo)

| PM Reply | Action |
|----------|--------|
| A / 接 / 排入 | iCafe comment "已确认排入本期"; push prd-agent usage tip |
| B / 暂缓 | iCafe comment "已纳入待排期"; set biweekly reminder |
| C + reason | iCafe comment "暂不处理：{reason}"; notify creator |
| Unrecognized | Reply: "请回复 A(接)/B(暂缓)/C(不接)+原因" |

### 3. Comment Classifier (LLM)

**Trigger**: 监听 iCafe 服务号推送到如流的「新评论」消息

**Pre-filter (no LLM)**:
- Skip comments by Dodo itself (prefix `[Dodo]`)
- Skip system-generated comments

**LLM Classification Prompt**:

```
你是需求管理助手。判断以下 iCafe 评论的类型。

【评论内容】{comment_content}
【评论人】{commenter}
【卡片标题】{card_title}

分类（返回一个）：
- PRD_OUTPUT：包含 PRD 文档链接或原型链接
- FEEDBACK：质疑、修改建议、问题
- CONFIRM：确认、同意、无异议
- DISCUSSION：普通讨论，无需触发动作

返回JSON：{"type":"xxx","summary":"一句话摘要"}
```

**Post-classification actions**:

| Type | Action |
|------|--------|
| PRD_OUTPUT | Notify PM + creator: "PRD已产出，请Review" |
| FEEDBACK | Notify PM: summary + ask A(优化)/B(维持)/C(部分采纳) |
| CONFIRM | Notify PM: "创建人已确认，可进入下一步" |
| DISCUSSION | No action |

### 4. Notification Dispatcher

**Channel**: 如流 personal message

**Templates**:

#### New card pending
```
📋 新需求待判定
标题：{card_title}
创建人：@{creator}
链接：{icafe_url}

请确认：A.接，本期排入 / B.暂缓 / C.不接+原因
```

#### prd-agent tip
```
📝 需求「{card_title}」已确认排期
生成PRD：ducc/comate 输入 /prd-agent {icafe_url}
```

#### PRD output notify
```
📄 PRD已生成
需求：{card_title}
链接：{icafe_url}
@{pm} @{creator} 请Review，有问题请在iCafe评论指出。
```

#### Feedback notify
```
💬「{card_title}」收到反馈
反馈人：@{commenter}
摘要：{summary}

请确认：A.按反馈优化 / B.维持原版 / C.部分采纳
```

#### Daily summary
```
📋 待处理需求（共{count}条）
{items: "序号. 「标题」— @创建人，等待N天"}
👉 请回复 卡片序号+A/B/C 确认优先级
```

#### Overdue reminder
```
⏰ 以下需求已等待超过3个工作日
{overdue_items}
请尽快处理或回复C+原因关闭。
```

### 5. Scheduled Tasks

| Task | Cron | Logic |
|------|------|-------|
| Daily summary | `6 10 * * 1-5` | 汇总未响应卡片，推送PM |
| Overdue check | `0 14 * * 1-5` | >3工作日未响应，单独提醒 |
| Biweekly remind | `0 10 1,15 * *` | "暂不排期"卡片重评估提醒 |

### 6. Optimization Advisor (Optional, P3)

**Trigger**: Comment classified as FEEDBACK + PM chooses "按反馈优化"

**LLM Prompt**:
```
基于反馈给出PRD优化建议：
【原PRD摘要】{prd_summary}
【反馈】{feedback}
输出：1.问题要点 2.修改方向 3.是否需重跑prd-agent
```

## Anti-Loop Protection

- Dodo comments prefixed with `[Dodo]` → Webhook skips
- Same card+event type dedup within 24h
- Ignore Dodo's own 如流 messages in callback

## Error Handling

| Scenario | Strategy |
|----------|----------|
| iCafe服务号消息遗漏 | 每日 14:00 主动轮询 iCafe API 补偿 |
| PM reply unrecognized | Guide: "请回复A/B/C" |
| LLM timeout/failure | Degrade to generic "收到新评论，请查看" |
| Duplicate notification | Card ID + event type 24h dedup |

## Configuration

| Key | Description | Default |
|-----|-------------|---------|
| `pm_user_id` | PM 如流 ID | Required |
| `icafe_space` | 监听的 iCafe 空间 | Required |
| `card_type_filter` | 监听卡片类型 | `Feature` |
| `overdue_days` | 超时天数 | `3` |
| `daily_summary_cron` | 每日汇总时间 | `6 10 * * 1-5` |
| `llm_model` | LLM 模型 | `ERNIE-4.5` |
| `dodo_prefix` | Dodo评论标识 | `[Dodo]` |
| `product_group_id` | 产品群 ID (如流) | `11863412` |

## Phased Rollout

| Phase | Scope | Acceptance |
|-------|-------|------------|
| **P0** | 新卡检测 + PM通知 + 回复解析 | 新卡1min内通知；回复后iCafe有评论 |
| **P1** | 评论Webhook + LLM分类 + 自动通知 | PRD评论后PM+创建人收到通知 |
| **P2** | 每日汇总 + 超时提醒 | 每日10:06收到汇总；超时卡片被提醒 |
| **P3** | 优化建议生成 + 多轮管理 | 反馈后30min内产出建议 |

## Integration APIs

| System | APIs Used |
|--------|-----------|
| iCafe | 查询卡片列表、获取详情、添加评论、查询评论 |
| 如流 | 发送个人消息、接收消息回调 |
| LLM (ERNIE) | 评论分类 (<5s)、优化建议 (<30s) |
