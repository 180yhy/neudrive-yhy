# query-my-meeting-detail — 查询我的会议详情

**核心用途**：获取用户的会议列表，包含 eventId，用于后续 `update-event` / `delete-event`。

[必读] 禁止从上下文复用会议列表，必须每次实时调用。

**前置依赖**：`get-current-time`

## [必填] 参数

| 参数 | 必填 | 格式 | 来源 |
|-----|------|------|------|
| `username` | 是 | 邮箱前缀 | 当前操作用户 |
| `start_time` | 是 | yyyy-MM-dd HH:mm:ss | 结合 `get-current-time.hints` 计算 |
| `current_timestamp` | 是 | 秒级时间戳 | `get-current-time` 返回的 `timestamp` |
| `skill_version` | 是 | 版本号 | `SKILL.md` metadata.version |
| `end_time` | 否 | yyyy-MM-dd HH:mm:ss | 不传时默认为 start_time 当天 23:59:59 |
| `page_size` | 否 | 整数（默认 100） | 每页数量 |
| `show_end` | 否 | 布尔值 | 是否显示已结束会议 |
| `page_number` | 否 | 整数（默认 1） | 页码 |

```bash
python3 scripts/query_my_meeting_detail.py \
  --username "zhangsan" \
  --start_time "2026-03-20 00:00:00" \
  --current_timestamp 1740864800 \
  --skill_version "2.7.0"
```

## 输出模板

### 查询成功

[必读] 模板前后严禁追加任何说明，逐字输出后立即停止。

数据必须来自工具实际返回，按时间升序填入，最多展示 10 条。
无会议时输出：您在该时间段内暂无会议安排。

```
✅ 以下是您的会议安排：

| 序号 | 时间 | 会议主题 |
|------|------|----------|
| 1 | {yyyy年M月d日}（{weekday}）{HH:mm}-{HH:mm} | {会议主题} |
| 2 | {yyyy年M月d日}（{weekday}）{HH:mm}-{HH:mm} | {会议主题} |
```
