# conflict-coordination — 冲突协调

**核心用途**：向冲突人员发送协调卡片，收集反馈，由子 Agent 轮询后返回汇总结果。

**前置依赖**：`get-current-time`

## [必读] 关键约束

- [必读] `conflict_emails` 必须排除 organizer 本人邮箱。协调卡片只发给参会人中存在冲突的**其他人**，不含创建会议的用户本人。
- [必读] `send_card` 成功后**主 Agent 必须立即输出「发送卡片后」模板，不得跳过，不得替换为其他文字**
- [必读] **主 Agent 禁止调用 `sessions_yield`**；启动子 Agent 后等待其自动返回结果即可

---

## 步骤 1：发送协调卡片（send_card）

### 推荐时间段构建规则

协调卡片中会附带「推荐时间段」供冲突人员参考选择。AI 需要在调用 send_card 前自行构建：

- **来源**：从 `query-schedule` 返回的空闲时段中挑选
- **时长要求**：每个推荐时间段的时长**必须与原会议时长一致**（如原会议 14:00-15:00 为 1 小时，则推荐时段也必须是连续 1 小时）
- **不得重复**：每个推荐时间段**不得与原会议时间完全一致**，否则毫无意义
- **数量**：至少 1 个，至多 3 个
- **`recommend_time_count` 含义**：该推荐时段仍有冲突的人数（0 = 全员空闲，为最优推荐）

### 参数

| 参数 | 必填 | 格式 | 来源 |
|-----|------|------|------|
| `conflict_emails` | 是 | 逗号分隔邮箱（排除 organizer） | `query-schedule` 冲突用户 |
| `meeting_time` | 是 | yyyy-MM-dd HH:mm-HH:mm | 会议时间范围 |
| `meeting_subject` | 是 | 会议主题 | 用户输入 |
| `username` | 是 | 邮箱前缀 | 当前操作用户 |
| `recommend_time1` | 是 | MM月dd日 HH:mm-HH:mm | 推荐时间段1（按上方规则构建） |
| `output_file` | 是 | 文件绝对路径 | 如 `/tmp/coordination_cards.json` |
| `current_timestamp` | 是 | 秒级时间戳 | `get-current-time.timestamp` |
| `skill_version` | 是 | 版本号 | `SKILL.md` metadata.version |
| `recommend_time1_count` | 否 | 整数（默认 0） | 推荐时间段1的冲突人数 |
| `recommend_time2` | 否 | MM月dd日 HH:mm-HH:mm | 推荐时间段2 |
| `recommend_time2_count` | 否 | 整数（默认 0） | 推荐时间段2的冲突人数 |
| `recommend_time3` | 否 | MM月dd日 HH:mm-HH:mm | 推荐时间段3 |
| `recommend_time3_count` | 否 | 整数（默认 0） | 推荐时间段3的冲突人数 |

**成功返回关键字段**：`emailToDisplayName`（JSON 对象，脚本自动通过接口查询，包含组织者和冲突人员的 email→中文姓名 映射，如 `{"zhangsan@baidu.com": "张三", "lisi@baidu.com": "李四"}`）

### 调用示例

```bash
python3 scripts/send_card.py \
  --conflict_emails "zhangsan@baidu.com,lisi@baidu.com" \
  --meeting_time "2026-03-20 14:00-15:00" \
  --meeting_subject "项目评审会议" \
  --username "wangwu" \
  --current_timestamp 1740864800 \
  --skill_version "2.8.0" \
  --recommend_time1 "3月20日 16:00-17:00" \
  --recommend_time1_count 0 \
  --recommend_time2 "3月20日 17:00-18:00" \
  --recommend_time2_count 1 \
  --output_file "/tmp/coordination_cards.json"
```

### 输出模板：发送卡片后

[必读] send_card 成功后必须立即输出，**模板前后严禁追加任何说明**。`{收卡人员姓名}` 从返回的 `emailToDisplayName` 中取中文姓名。

```
✅ 我已经发送协调卡片给{收卡人员姓名，顿号分隔}，正在等待他们的反馈

我正在后台等待回复（最长1小时），收集到反馈后会直接发消息通知您，你可以继续执行其他任务。
```

---

## 步骤 2：启动子 Agent 轮询（sessions_spawn + poll_card）

输出「发送卡片后」模板后，**主 Agent 必须立即调用 `sessions_spawn`** 启动子 Agent 执行轮询和意图分析。

### poll_card 参数

| 参数 | 必填 | 格式 | 来源 |
|-----|------|------|------|
| `cards_file` | 是 | 文件路径 | send_card 的 `output_file` 值 |
| `username` | 是 | 邮箱前缀 | 当前操作用户 |
| `max_wait` | 否 | 整数（默认 3600） | 最大等待时间（秒） |

### sessions_spawn 调用方式

使用 `sessions_spawn` 工具，参数如下：

| 参数 | 值 |
|------|----|
| `mode` | `"run"` |
| `runtime` | `"subagent"` |
| `timeoutSeconds` | `600` |
| `task` | 按下方模板填充 |

### task 模板

`{poll_card_path}`、`{output_file}`、`{username}`、`{emailToDisplayName}` 按实际值替换。

其中 `{emailToDisplayName}` 直接使用 send_card.py 返回的 `emailToDisplayName` JSON 对象，序列化为字符串传入。

```
执行冲突协调反馈收集与意图分析。

1. 执行轮询脚本收集反馈：
python3 {poll_card_path} --cards_file {output_file} --username {username} --max_wait 600

2. 解析脚本输出的 JSON 中 feedbacks 数组，对每条 raw_response 做意图分析，输出结构化 JSON：
{
  "feedbacks": [
    {"display_name": "中文姓名", "raw_response": "原文", "intent": "接受/拒绝/建议其他时间/有条件接受/不明确/未响应", "time_suggestion": null}
  ]
}

意图分类规则：
- 接受：明确同意参加
- 拒绝：明确表示不参加
- 建议其他时间：提出具体替代时间（提取到 time_suggestion）
- 有条件接受：附带条件的同意
- 不明确：无法判断意图
- 未响应：status=timeout 的人员

姓名映射：{emailToDisplayName}
注意：display_name 必须使用中文真实姓名，禁止用 username（邮箱前缀）替代。输出 JSON 后自动终止。
```

### 子 Agent 返回值示例

子 Agent 完成轮询和意图分析后，返回如下格式的 JSON。主 Agent 据此生成「协调结果汇总」模板：

```json
{
  "feedbacks": [
    {
      "display_name": "张三",
      "raw_response": "那个时间我有另一个会，能不能改到4点？",
      "intent": "建议其他时间",
      "time_suggestion": "16:00-17:00"
    },
    {
      "display_name": "李四",
      "raw_response": "好的没问题",
      "intent": "接受",
      "time_suggestion": null
    }
  ]
}
```

未响应示例（轮询超时未回复）：
```json
{
  "display_name": "王五",
  "raw_response": "",
  "intent": "未响应",
  "time_suggestion": null
}
```

---

## 步骤 3：协调结果汇总

主 Agent 接收子 Agent 返回的意图分析结果后，按以下规则动态生成个性化输出（规则驱动模板，非逐字模板）。

### 汇总模板

```
✅ 冲突协调反馈汇总

原定时间：{yyyy年M月d日}（{weekday}）{HH:mm}-{HH:mm}
反馈汇总：
| 姓名 | 反馈结果 |
|------|----------|
| {姓名} | {反馈内容} |

建议方案：
{AI 根据下方规则动态生成编号选项}

**您想选择哪种方案？可以回复我对应的序号（例如：1）。**
```

### 建议方案生成规则

按需组合，编号从 1 开始：

| 选项类型 | 出现条件 | 描述规则 |
|----------|---------|---------|
| 换个时间 | 始终保留 | 说明原因，如「张三和李四空闲不一致，帮您查全员空闲时段」 |
| 直接创建 | 始终保留 | 列出受影响的人，有人明确不能参加则注明「可能缺席」 |
| 采纳方案 | 仅当有具体替代时间时 | 写明采纳时间及影响，仍有冲突则标注「仍可能缺席」 |

[必读] 末尾「您想选择哪种方案？可以回复我对应的序号（例如：1）。」**必须完整输出**，不得省略。

### 用户选择后

- 「换个时间」→ 调用 query-schedule 查询全员空闲时段，注意推荐时间段时长与会议时长保持一致
- 「直接创建」→ 原定时间重新发起 create-event 完整流程（含调用前确认）
- 「采纳方案」→ 协调反馈中的建议时间替换原定时间，重新发起 create-event 完整流程（含调用前确认）
