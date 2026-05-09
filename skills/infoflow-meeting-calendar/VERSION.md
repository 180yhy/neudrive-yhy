# 版本更新记录

## v2.8.0 (2026-04-16)

### 升级
- 日程接口从 v2 升级到 v3：`/events/v2` → `/events/v3`（create/update/delete 均已更新）
- create/update 接口：ugateToken 同时写入请求体（`ugateToken` 字段）
- delete 接口：ugateToken 写入 query param，HTTP 方法从 POST 改为 GET

### 新增
- 会议室预订时间与会议时间解耦：create/update-event 新增 `room_start_time` / `room_end_time` 参数，对应 v3 接口 `roomStartTime` / `roomEndTime`
- query-room 输出新增 `room_time_range` 字段：包含会议室与请求时段的实际可用交集及 `full_cover` 标志
- 新增「无可用会议室推荐」交互模板：会议室仅部分时间空闲时，向用户展示推荐方案并等待确认

---

## v2.7.0 (2026-04-15)

### 重构
- 将 api_references.md（861行）和 response_templates.md（668行）按工具拆分为 tools/ 目录下12个独立文件
- 每个工具文件整合参数规则+映射表+输出模板+错误处理，一次 Read 即可获取完整信息
- SKILL.md 工具回复规则更新：从读取 assets/response_templates.md 改为读取 tools/{tool-name}.md

### 优化
- AI 执行任务 read 调用次数：10-15次 → 4-5次（减少 60%）
- token 消耗（文档读取）：13000 tokens → 约 4000 tokens（减少 70%）

---

## v2.6.0 (2026-04-10)

### 新增
- 添加日志记录功能提醒，操作完成后提示调用 `log_skill.py`
- 在 `api_references.md` 中添加"后置操作：日志记录"说明

### 优化
- 移除冗余的"强制前置确认检查"提示，精简输出
- 优化 `update-event` 会议室操作规则说明
- 加强"实时查询"约束，禁止从上下文复用数据

### 修复
- 修复 `query-email` 示例参数错误（`name` → `names`）
- 修复 `query-my-meeting-detail` 示例缺少 `start_time` 参数
- 修复脚本路径引用问题

---

## v2.5.0 (2026-04-03)

### 新增
- 支持会议创建、修改、删除操作
- 支持会议室查询与预订
- 支持日程忙闲查询
- 支持冲突协调功能

### 核心功能
- 时间戳校验机制
- 版本校验机制
- 灰度名单检查