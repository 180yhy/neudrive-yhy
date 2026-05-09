# delete-event — 删除会议

**核心用途**：删除会议并取消会议室预定。

**前置依赖**：`get-current-time` → `query-my-meeting-detail`（获取 eventId）

## [必读] 取消策略

- [必读] **单个会议**：静默执行，**无需二次确认**，直接调用后输出「取消成功」模板
- [必读] **多个会议**（涉及 ≥ 2 个不同 eventId）：先输出「批量取消确认」模板，用户确认后逐条调用
- [必读] **严禁**在单会议场景下输出「确认取消/暂不取消」选项，违反视为严重错误

## [必填] 参数

| 参数 | 必填 | 格式 | 来源 |
|-----|------|------|------|
| `event_id` | 是 | 日程ID | `query-my-meeting-detail` 返回的 `event_id` |
| `username` | 是 | 邮箱前缀 | 当前操作用户 |
| `current_timestamp` | 是 | 秒级时间戳 | `get-current-time.timestamp` |
| `skill_version` | 是 | 版本号 | `SKILL.md` metadata.version |

```bash
python3 scripts/delete_event.py \
  --event_id "evt_xxx" \
  --username "wangwu" \
  --current_timestamp 1740864800 \
  --skill_version "2.7.0"
```

**成功返回关键字段**：`roomCancelled`（bool）

## 输出模板

### 批量取消确认（≥2个会议，模板前后严禁追加说明）

时间格式：必须使用 `{yyyy年M月d日}（{weekday}）{HH:mm}-{HH:mm}`，严禁使用 `4/13`、`4-13`、`2026-04-13` 等格式。
警告句：任意一个会议有预订会议室时，追加「，相关会议室将同步退订」；全部无会议室时删除该短语。

```
⚠️ 即将取消以下 {N} 个会议，请确认：

| 序号 | 主题 | 时间 | 地点 |
|------|------|------|------|
| 1 | {subject} | {yyyy年M月d日}（{weekday}）{HH:mm}-{HH:mm} | {会议室全称 / 远程会议} |
| 2 | {subject} | {yyyy年M月d日}（{weekday}）{HH:mm}-{HH:mm} | {会议室全称 / 远程会议} |

⚠️ 取消后将向所有参会人发送通知。（任意一个有预订会议室时改为：取消后将向所有参会人发送通知，相关会议室将同步退订。）

1. 确认全部取消
2. 暂不取消

**您想选择哪种方案？可以回复我对应的序号（例如：1）。**
```

### 非组织者无法取消

时间格式：必须使用 `{M月d日}（{weekday}）{HH:mm}-{HH:mm}`，严禁使用 `4/13`、`4-13` 等格式。
部分可取消时：先输出此模板，再对可取消项继续执行。全部不可取消时：仅输出此模板。

```
⚠️ 以下 {N} 个会议您无法取消（您不是组织者）：

· {M月d日}（{weekday}）{HH:mm}-{HH:mm} 的{subject}（组织者：{organizer_name}）

如需取消，请联系组织者本人操作。
```

### 取消成功

尾句：有预订会议室时追加「会议室已退订」；无会议室时删除该短语。
`roomCancelled=false` 时跳转「会议室退订失败」模板（见 [error-handling.md](error-handling.md)）。

```
✅ 会议取消成功

📅 主题：{subject}
⏱️ 时间：{yyyy年M月d日}（{weekday}）{HH:mm}-{HH:mm}
🏢 地点：{会议室全称 / 远程会议}
👥 参会人员：{attendees，顿号分隔，展示姓名}

· 已向所有参会人发送取消通知。（有预订会议室时改为：已向所有参会人发送取消通知，会议室已退订）。
```
