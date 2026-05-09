# query-schedule — 查询日程忙闲

**核心用途**：查询指定用户在指定时间段的日程状态。

[必读] 禁止从上下文复用日程状态，必须每次实时调用。

**前置依赖**：`get-current-time` → `query-email`

## [必填] 参数

| 参数 | 必填 | 格式 | 来源 |
|-----|------|------|------|
| `attendee_emails` | 是 | 逗号分隔邮箱 | `query-email` 返回的 `email` 字段 |
| `start_time` | 是 | yyyy-MM-dd HH:mm:ss | 结合 `get-current-time.hints` 计算 |
| `end_time` | 是 | yyyy-MM-dd HH:mm:ss | 结合 `get-current-time.hints` 计算 |
| `username` | 是 | 邮箱前缀 | 当前操作用户 |
| `current_timestamp` | 是 | 秒级时间戳 | `get-current-time` 返回的 `timestamp` |
| `skill_version` | 是 | 版本号 | `SKILL.md` metadata.version |

```bash
python3 scripts/query_schedule.py \
  --attendee_emails "zhangsan01@baidu.com" \
  --start_time "2026-03-20 14:00:00" \
  --end_time "2026-03-20 18:00:00" \
  --username "wangwu" \
  --current_timestamp 1740864800 \
  --skill_version "2.7.0"
```

## 返回结构

```json
{
  "success": true,
  "slots": [
    {
      "start_time": "14:00",
      "end_time": "16:00",
      "is_all_free": true
    },
    {
      "start_time": "16:00",
      "end_time": "17:00",
      "is_all_free": false,
      "busy_users": ["zhangsan@baidu.com"],
      "busy_user_names": ["张三"]
    }
  ]
}
```

**字段说明**：
- `is_all_free`：该时段所有被查询人员是否都空闲
- `busy_users` / `busy_user_names`：该时段有日程冲突的人员邮箱和姓名（仅 `is_all_free=false` 时出现）
- 相邻且 `busy_users` 相同的时段已自动合并，结果按忙碌人数升序排列

## 冲突判定规则

[必读] AI 必须按以下规则判断是否存在冲突，**不得自行推断或跳过**：

1. **找出会议时段内的冲突人员**：遍历返回的 `slots`，收集所有 `busy_users` 中的邮箱
2. **排除 organizer**：从冲突人员集合中剔除当前订会人（`{username}@baidu.com`）。即使订会人自己在该时段有其他日程，也不算冲突
3. **判定结果**：
   - 排除 organizer 后仍有冲突人员 → **存在冲突**，输出「冲突处理」模板
   - 排除 organizer 后无冲突人员 → **无冲突**，直接进入下一步，**禁止输出冲突模板**

## 输出模板

### 冲突处理

[必读] 检测到冲突时，必须立即停止当前流程，直接输出本模板等待用户选择；**模板前后严禁追加任何说明**；严禁自行推断后跳过模板。
[必读] **逐字输出以下内容，不要包裹在代码块中，不要输出 ``` 标记**：

✅ 发现{冲突人员姓名，顿号分隔}在该时间有冲突，您希望如何处理？

1. 协调时间 - 发送协调卡片给他们，让他们选择
2. 换个时间 - 我可以帮您查询空闲时间段
3. 强制创建 - 仍然创建会议，{冲突人员姓名，顿号分隔}会收到会议通知

**您想选择哪种方案？可以回复我对应的序号（例如：1）。**

无冲突时直接进入下一步，**禁止输出冲突模板**。

### 查询空闲时段结果

触发：用户选择「换个时间」后查到空闲时段，或用户主动请求查询空闲时间。
[必读] 输出本模板时，模板前后严禁追加任何推荐说明，逐字输出后立即停止。
[必读] 推荐的空闲时段时长**必须与原会议时长一致**。例如原会议为 9:00-10:00（1小时），则每个推荐时段也必须是连续 1 小时的空闲区间；不得推荐时长不匹配的时段。
[必读] **逐字输出以下内容，不要包裹在代码块中，不要输出 ``` 标记**：

✅ 以下是{人员姓名，顿号分隔}的空闲时段（{yyyy年M月d日}（{weekday}））：

| 序号 | 时间段 |
|------|--------|
| 1 | {HH:mm}-{HH:mm} |
| 2 | {HH:mm}-{HH:mm} |

**您希望选择哪个时间段？可以回复序号，或直接告诉我您希望的时间。**
