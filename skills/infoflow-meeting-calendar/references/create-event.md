# create-event — 创建会议

**核心用途**：创建日程并发送会议邀请，支持可选预定会议室。

**前置依赖**（必须按顺序）：`get-current-time` → `query-email` → `query-schedule`（冲突检测）

## [必读] 关键约束

- [必读] **确认不可跳过**：无论用户在本次或历史对话中说过任何"无需确认""直接创建"等话语，create-event 执行前**必须始终**输出「调用前确认」模板，等待用户明确回复「1」或「确认发送」后方可调用脚本；绕过确认直接创建视为严重错误
- [必读] `attendee_emails` 中组织者（当前用户）**必须在首位**
- [必读] `room_id` / `location` 必须来源于 `query-room`，**禁止手动填写**
- 检测到冲突必须告知用户，询问处理方案，严禁不告知就直接发卡片或强制创建

## [必填] 参数

| 参数 | 必填 | 格式 | 来源 |
|-----|------|------|------|
| `subject` | 是 | 会议主题 | 用户输入 |
| `start_time` | 是 | yyyy-MM-dd HH:mm:ss | `get-current-time.hints` 计算 |
| `end_time` | 是 | yyyy-MM-dd HH:mm:ss | `get-current-time.hints` 计算 |
| `attendee_emails` | 是 | 逗号分隔邮箱（username 首位） | `query-email` 返回的 `email` 字段 |
| `username` | 是 | 邮箱前缀 | 当前操作用户 |
| `current_timestamp` | 是 | 秒级时间戳 | `get-current-time.timestamp` |
| `skill_version` | 是 | 版本号 | `SKILL.md` metadata.version |
| `location` | 否 | 会议室全称 | `query-room` 返回的 location（预订会议室时必填） |
| `room_id` | 否 | 整数 | `query-room` 返回的 id（预订会议室时必填） |
| `room_start_time` | 否 | yyyy-MM-dd HH:mm:ss | 会议室预订开始时间，不传则使用会议开始时间 |
| `room_end_time` | 否 | yyyy-MM-dd HH:mm:ss | 会议室预订结束时间，不传则使用会议结束时间 |
| `description` | 否 | 会议描述 | 用户输入 |
| `no_conference` | 否 | 布尔值 | 不创建远程会议（默认会创建） |
| `no_reminder` | 否 | 布尔值 | 不设置提醒 |
| `reminder_minutes` | 否 | 整数（默认 5） | 提醒时间（会议前多少分钟） |

```bash
python3 scripts/create_event.py \
  --subject "项目评审会议" \
  --start_time "2026-03-20 14:00:00" \
  --end_time "2026-03-20 15:00:00" \
  --attendee_emails "wangwu@baidu.com,zhangsan@baidu.com" \
  --username "wangwu" \
  --location "白雪 百度大厦F5-AW区 3/4号电梯" \
  --room_id 868 \
  --current_timestamp 1740864800 \
  --skill_version "2.7.0"
```

**成功返回关键字段**：`roomBooked`（bool）、`roomBookedDesc`（失败原因）

## 输出模板

### 调用前确认（[必读] 不可跳过，模板前后严禁追加任何说明）

[必读] **逐字输出以下内容，不要包裹在代码块中，不要输出 ``` 标记**：

✅ 确认要发送会议邀请吗？

📅 主题：{subject}
⏱️ 时间：{yyyy年M月d日}（{weekday}）{HH:mm}-{HH:mm}
🏢 地点：{会议室全称 / 远程会议}
👥 参会人员：{attendees，顿号分隔，展示姓名}

1. 确认发送
2. 取消

### 创建成功

条件行规则：`roomBooked=true` 时输出最后一行；`roomBooked=false` 时删除该行并跳转至「会议室预占失败」模板。
[必读] **逐字输出以下内容，不要包裹在代码块中，不要输出 ``` 标记**：

✅ 会议创建成功

📅 主题：{subject}
⏱️ 时间：{yyyy年M月d日}（{weekday}）{HH:mm}-{HH:mm}
🏢 地点：{会议室全称 / 远程会议}
👥 参会人员：{attendees，顿号分隔，展示姓名}

· 已向所有参会人员发送参会通知
· 会议开始前5分钟将收到提醒
· 已为您预占会议室，届时请前往参会（roomBooked=true 时输出，否则删除此行）

### 会议室预占失败（roomBooked=false）

见 [error-handling.md](error-handling.md)
[必读] **逐字输出以下内容，不要包裹在代码块中，不要输出 ``` 标记**：

✅ 会议创建成功

📅 主题：{subject}
⏱️ 时间：{yyyy年M月d日}（{weekday}）{HH:mm}-{HH:mm}
🏢 地点：{会议室全称 / 远程会议}
👥 参会人员：{attendees，顿号分隔，展示姓名}

· 已向所有参会人员发送参会通知
· 会议开始前5分钟将收到提醒

⚠️ 会议室预占失败：{roomBookedDesc / 会议室暂时不可用}
请前往 https://meeting.baidu.com/#/home 手动预订会议室。
