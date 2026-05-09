---
name: ai-meeting-recap
description: AI上文回顾生成器。当用户提到「AI上文回顾」「ai-meeting-recap」「帮我准备 XXX 会议的会前材料/会前准备」等关键词时触发。根据 eventId 自动汇总会议基本信息、参会人、上次会议纪要与待办、关联文档，生成结构化的上文回顾并通过如流单聊推送给用户本人。依赖 `infoflow-calendar` skill（日程/会议数据）和 `infoflow-im-message` skill（消息推送）。
---

# AI上文回顾

> **版本**：v1.0.0 | **发布日期**：2026-04-07

## 目标

根据用户提供的 eventId，自动生成一份结构化的「AI上文回顾」，包含：

1. 会议基本信息（主题、时间、地点、组织者、参会人、入会链接）
2. 会议描述 / 议程
3. 上次会议回顾（AIGC 纪要摘要 + 未完成待办）
4. 关联文档列表

生成后通过如流单聊推送给用户本人。

## 依赖 Skill

| Skill | 用途 | 必需 |
|---|---|---|
| `infoflow-calendar` | 获取 Ugate-Token、日程详情、会议列表、会议 AIGC、会议 ASR | 是 |
| `infoflow-im-message` | 如流消息推送 | 是 |

**脚本路径约定**：

```bash
# infoflow-calendar 脚本目录
CALENDAR_SKILL_DIR="$(dirname "$SKILL_ROOT")/infoflow-calendar"

# infoflow-im-message 脚本目录
IM_SKILL_DIR="$(dirname "$SKILL_ROOT")/infoflow-im-message"
```

若上述目录不存在，必须提示用户先安装对应 skill，不得继续执行。

## 触发条件

当用户消息中包含以下关键词或意图时触发：

- 「AI上文回顾」「会前准备」「会前材料」「ai-meeting-recap」
- 「帮我准备 XXX 会议的 AI上文回顾」
- 「生成 XXX 的会前摘要」

用户必须提供 `eventId` 来唯一标识目标会议。若未提供，先引导用户提供 eventId，或通过 `infoflow-calendar` 的会议列表帮用户定位。

## 启用前检查

执行任何步骤前，先完成以下检查：

1. **检查 infoflow-calendar skill 是否可用**：确认 `$CALENDAR_SKILL_DIR/scripts/get_token.sh` 存在
2. **检查 infoflow-im-message skill 是否可用**：确认 `$IM_SKILL_DIR/scripts/setup.sh` 存在
3. **获取 Ugate-Token**：按 `infoflow-calendar` 的标准流程调用 `get_token.sh`（优先无参数调用读缓存）
4. **初始化如流消息凭证**：执行 `eval $("$IM_SKILL_DIR/scripts/setup.sh")`

任何一步失败，按 `infoflow-calendar` / `infoflow-im-message` 各自的失败处理流程指引用户解决，不得跳过继续。

## 标准执行流程

### Step 1: 获取当前会议详情

```bash
"$CALENDAR_SKILL_DIR/scripts/get_event.sh" "$UGATE_TOKEN" "<eventId>"
```

从响应 `data` 中提取并暂存以下字段：

| 字段 | 用途 |
|---|---|
| `subject` | 会议主题 |
| `start` / `end` | 开始/结束时间（秒级时间戳，展示时按 Asia/Shanghai 转换） |
| `location` | 地点 |
| `organizer.displayName` | 组织者姓名 |
| `attendees[].displayName` / `attendees[].email` | 参会人列表 |
| `body` | 会议描述 / 议程 |
| `conference.bzContent` | 解析 JSON 字符串，提取 `invitation_url`、`pin` |
| `files[]` / `knowledgeFiles[]` | 关联文档 |
| `type` | 日程类型（0=单日程，3=循环日程） |
| `recurrenceRule` | 循环规则（若有） |

若接口失败（如 401、403、410），按 `infoflow-calendar` 的错误处理规范处理，不继续后续步骤。

### Step 2: 定位上次会议

按以下优先级尝试定位上一次会议：

#### 策略 A：循环会议匹配（优先）

若当前日程 `type=3` 或响应中包含 `recurrenceRule`，说明是循环会议系列：

1. 计算过去 7 天的时间范围（`beginTime` = 当前时间 - 7天，`endTime` = 当前会议 start）
2. 调用 `list_meetings.sh` 查询该时间范围的会议列表
3. 在列表中查找与当前会议 subject 完全相同、且 `meetingProgressStatus=ENDED` 的最近一条
4. 取其 `eventId` 作为上次会议标识

#### 策略 B：主题匹配（次选）

若策略 A 不适用或未命中：

1. 同样查询过去 7 天的会议列表
2. 在列表中查找 `subject` 与当前会议相同或高度相似（去除日期后缀后比较）、且 `meetingProgressStatus=ENDED` 的最近一条

#### 策略 C：会议文档匹配（兜底）

若策略 A、B 均未命中：

1. 检查当前日程的 `files[]` 和 `knowledgeFiles[]` 中是否有包含「纪要」「会议记录」「meeting notes」等关键词的文档
2. 若有，在 AI上文回顾中备注「发现关联纪要文档」并展示链接

**匹配失败时不报错**，上次会议回顾模块整体不展示。

### Step 3: 获取上次会议 AIGC 纪要

若 Step 2 成功定位到上次会议的 `eventId`：

```bash
"$CALENDAR_SKILL_DIR/scripts/get_meeting_aigc.sh" "$UGATE_TOKEN" "<prevEventId>"
```

从响应中提取（过滤 `isDeleted=true`）：

| resultType | 标签 | 用于 AI上文回顾的区块 |
|---|---|---|
| 1 | 待办 | 「未完成待办」 |
| 2 | 主题 | 辅助展示 |
| 3 | 概要（摘要） | 「纪要摘要」 |
| 4 | 结论 | 「纪要摘要」 |
| 8 | 会议决策 | 「纪要摘要」 |

**AIGC 为空时**：尝试调用 ASR 作为备选：

```bash
"$CALENDAR_SKILL_DIR/scripts/get_meeting_asr.sh" "$UGATE_TOKEN" "<prevEventId>"
```

若 ASR 也为空，整个「上次会议回顾」模块不展示。

若 ASR 有内容，提取关键发言摘要（取最后 5~10 条发言），在 AI上文回顾中以简要列表形式展示。

### Step 4: 提取关联文档

从 Step 1 获取的日程详情中：

- `data.files[]`：提取 `fileName`、`url`
- `data.knowledgeFiles[]`：提取 `fileName`、`url`

若均为空，整个「相关文档」模块不展示。

### Step 5: 组装 AI上文回顾

将以上信息组装为 Markdown 格式：

```markdown
## AI上文回顾：{subject}

### 基本信息
- 时间：{start转北京时间} ~ {end转北京时间}
- 地点：{location}（仅 location 非空时展示此行）
- 组织者：{organizer.displayName}
- 参会人：{attendee1.displayName}、{attendee2.displayName}、...
- 入会链接：{invitation_url}（PIN: {pin}）（仅 invitation_url 非空时展示此行）

### 议程 / 会议描述（仅 body 非空时展示此整块）
{body内容}

### 上次会议回顾（仅有纪要摘要、未完成待办或关联纪要文档至少一项时展示此整块）
**纪要摘要**（仅有内容时展示）
{AIGC 概要/结论/决策内容}

**未完成待办**（仅有内容时展示）
{AIGC 待办列表}

**关联纪要文档**（仅策略C命中且AIGC/ASR均为空时展示）
发现以下关联纪要文档，可查阅了解上次会议内容：
- {fileName}: {url}

### 相关文档（仅文档列表非空时展示此整块）
{文档列表，每项为 "- {fileName}: {url}"}

---
由 AI 生成 | {当前北京时间}
```

**格式要求**：

- **无内容不展示模块**：议程/会议描述、上次会议回顾、相关文档，若对应数据为空，整个模块（包括标题）均不输出，不填写任何占位文字
- 上次会议回顾模块内，纪要摘要和未完成待办各自独立判断：有内容才展示对应小节，不输出「暂无」等占位文字
- 所有时间戳按 `Asia/Shanghai` 转为 `YYYY-MM-DD HH:mm` 格式展示
- Markdown 内容中的换行在发送如流消息时必须用字面 `\n` 字符串，不能用真换行符
- 内容要精炼，**每个模块的文字内容尽量控制在 100 字以内**（超出时做摘要截断，保留最核心信息）
- **每场历史会议的总结内容（纪要摘要 + 未完成待办合计）不超过 150 字**，超出时优先保留待办，摘要做截断
- 如果上次会议纪要内容过长（超过 150 字），做摘要截断并标注「更多回顾请前往如流日历查看」

### Step 6: 预览确认

**推送前必须先向用户展示 AI上文回顾内容预览**，并询问：

> 以上是为「{subject}」生成的 AI上文回顾，将通过如流单聊发送给你。
>
> 确认发送请回复「确认」，取消请回复「取消」，需要修改请告诉我具体内容。

**用户确认后才可发送**，不得跳过预览直接推送。

### Step 7: 推送给用户本人

用户确认后：

1. 需要知道用户的如流账号（邮箱前缀），若上下文中未获取过，向用户询问
2. 将 Markdown 内容中的真换行符替换为字面 `\n` 字符串
3. 调用如流消息发送：

```bash
"$IM_SKILL_DIR/scripts/msg_send_single.sh" "<用户邮箱前缀>" "md" "<content>"
```

**发送失败时**：返回原始错误信息，不自动重试。提示用户检查如流凭证或稍后重试。

## 时间处理规则

与 `infoflow-calendar` 保持一致：

1. 涉及时间展示时，先把秒级时间戳按 `Asia/Shanghai` 转为 `YYYY-MM-DD HH:mm`
2. 涉及时间计算时（如「过去 7 天」），先执行 `date '+%Y-%m-%d'` 获取当前系统日期，禁止依赖模型内部日期感知
3. 计算 `beginTime`/`endTime` 后反向转回北京时间核对

## 错误处理

| 场景 | 处理方式 |
|---|---|
| eventId 未提供 | 引导用户提供，或通过会议列表帮用户定位 |
| infoflow-calendar skill 不可用 | 提示用户安装 infoflow-calendar skill |
| infoflow-im-message skill 不可用 | 提示用户安装 infoflow-im-message skill |
| Ugate-Token 获取失败 | 按 infoflow-calendar 的 token 失败流程处理 |
| 如流消息凭证获取失败 | 按 infoflow-im-message 的凭证失败流程处理 |
| 日程详情接口失败 | 返回错误码和修复建议，不继续 |
| 上次会议未找到 | 整个「上次会议回顾」模块不展示 |
| AIGC / ASR 为空 | 整个「上次会议回顾」模块不展示 |
| 关联文档为空 | 整个「相关文档」模块不展示 |
| 消息发送失败 | 返回原始错误，不自动重试 |

## 对用户的引导要求

每次执行前告诉用户：

- 当前正在执行哪一步
- 需要等待什么（如接口调用）
- 若某部分数据为空，说明原因

执行完成后告诉用户：

- AI上文回顾已通过如流发送给你
- 若部分信息缺失，说明缺失原因和后续可补充方式

## 输出风格

对用户的最终回复包含：

1. AI上文回顾内容预览（Markdown 格式）
2. 发送确认提示
3. 发送结果（成功/失败）
4. 接下来可以做什么（如「需要我帮你查看完整的上次会议 ASR 吗？」）

## 参考资料

- 日程/会议数据接口：参见 `infoflow-calendar` skill 的 `SKILL.md` 和 `references/api-summary.md`
- 消息发送接口：参见 `infoflow-im-message` skill 的 `SKILL.md`
