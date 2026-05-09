# update-event — 更新会议

**核心用途**：更新已有会议的主题、时间、参会人等。

**前置依赖**：`get-current-time` → `query-my-meeting-detail` → `query-email`（新参会人）→ `query-schedule`（冲突检测）

## [必读] 关键约束

- [必读] **先校验参会人身份**：获取目标会议后，必须检查当前用户是否在参会人列表中。**非参会人立即终止，输出「非参会人无法修改」模板，严禁继续执行**
- [必读] **增量覆盖**：仅传入需要修改的字段，未传入的字段保持原值不变。例如只改主题时，只需传 `subject`，无需传 `start_time`、`end_time` 等
- [必读] **参会人更新是全量覆盖，非增量**：`attendee_emails` 传入的列表会**整体替换**原参会人列表。因此：
  - **新增参会人**：必须传入「原会议全部参会人 + 新增人员」的完整列表
  - **移除参会人**：传入去掉目标人员后的完整列表
  - **不修改参会人**：不传 `attendee_emails` 参数即可
  - 若只传新增人员而遗漏原参会人，原参会人会被从会议中移除
  - [必读] **`attendee_emails` 首位必须与原始参会人列表首位一致**（即保持原始订会人在首位）
- [必读] **`attendee_emails` 必须包含当前用户**：当前操作用户的邮箱必须在列表中，否则会将自己从会议中移除

## 会议室操作场景

| 场景 | 必传参数 |
|-----|---------|
| 新增/更换会议室 | `book_room: true` + `room_id`（来自 query-room）+ `location`（来自 query-room）+ `room_start_time`、`room_end_time`（会议室实际可用时段） |
| 退订会议室 | `book_room: false` |
| 不涉及会议室 | 不传 `book_room` |

## [必填] 参数

| 参数 | 必填 | 格式 | 来源                                       |
|-----|------|------|------------------------------------------|
| `event_id` | 是 | 日程ID | `query-my-meeting-detail` 返回的 `event_id` |
| `username` | 是 | 邮箱前缀 | 当前操作用户                                   |
| `current_timestamp` | 是 | 秒级时间戳 | `get-current-time.timestamp`             |
| `skill_version` | 是 | 版本号 | `SKILL.md` metadata.version              |
| `subject` | 否 | 会议主题 | 用户输入                                     |
| `start_time` | 否 | yyyy-MM-dd HH:mm:ss | `get-current-time.hints` 计算              |
| `end_time` | 否 | yyyy-MM-dd HH:mm:ss | `get-current-time.hints` 计算              |
| `attendee_emails` | 否 | 逗号分隔邮箱 | `query-email` 返回的 `email` 字段             |
| `location` | 否 | 会议室全称 | `query-room` 返回的 location                |
| `room_id` | 否 | 整数 | `query-room` 返回的 id                      |
| `book_room` | 否 | "true" / "false" | 新增/更换会议室传 true，退订传 false                 |
| `room_start_time` | 否 | yyyy-MM-dd HH:mm:ss | 会议室预订实际开始时间                              |
| `room_end_time` | 否 | yyyy-MM-dd HH:mm:ss | 会议室预订实际结束时间                              |
| `description` | 否 | 会议描述 | 用户输入                                     |
| `reminder_minutes` | 否 | 整数 | 提醒时间（会议前多少分钟）                            |

```bash
python3 scripts/update_event.py \
  --event_id "evt_xxx" \
  --subject "新主题" \
  --start_time "2026-03-20 16:00:00" \
  --end_time "2026-03-20 17:00:00" \
  --username "wangwu" \
  --current_timestamp 1740864800 \
  --skill_version "2.7.0"
```

**成功返回关键字段**：`roomBooked`（bool）、`roomBookedDesc`（失败原因）

## 输出模板

### 非参会人无法修改

时间格式：必须使用 `{M月d日}（{weekday}）{HH:mm}-{HH:mm}`，严禁使用 `4/13`、`4-13` 等格式。

```
⚠️ 该会议您无法修改（您不是参会人）：

· {M月d日}（{weekday}）{HH:mm}-{HH:mm} 的{subject}（组织者：{organizer_name}）

只有会议参会人可以修改会邀，如需修改请联系参会人员操作。
```

### 调用前确认（模板前后严禁追加说明，逐字输出后立即停止）

```
✅ 会议信息修改

以下字段将被更新：
| 字段 | 修改前 | 修改后 |
|------|--------|--------|
| {变更字段名} | {修改前值} | {修改后值} |

完整会议详情（修改后）：
📅 主题：{subject}
⏱️ 时间：{yyyy年M月d日}（{weekday}）{HH:mm}-{HH:mm}
🏢 地点：{会议室全称 / 远程会议}
👥 参会人员：{attendees，顿号分隔，展示姓名}

1. 确认修改
2. 取消修改

**您想选择哪种方案？可以回复我对应的序号（例如：1）。**
```

### 修改成功

条件行规则：`roomBooked=true` 时输出最后一行；`roomBooked=false` 时删除并跳转至「会议室预占失败」模板（见 [error-handling.md](error-handling.md)）。

```
✅ 会议修改成功

变更内容：
| 字段 | 修改前 | 修改后 |
|------|--------|--------|
| {变更字段名} | {修改前值} | {修改后值} |

完整会议详情（修改后）：
📅 主题：{subject}
⏱️ 时间：{yyyy年M月d日}（{weekday}）{HH:mm}-{HH:mm}
🏢 地点：{会议室全称 / 远程会议}
👥 参会人员：{attendees，顿号分隔，展示姓名}

· 已向所有参会人员发送修改通知
· 会议开始前5分钟将收到提醒
· 已为您预占会议室，届时请前往参会（roomBooked=true 时输出，否则删除此行）
```
