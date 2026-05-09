# Memory

## User Preferences
- 用户：于慧妍 (yuhuiyan)
- **产出物归档规则**：所有 Ducc 产出物自动归档到 `/Users/yuhuiyan/Downloads/04-AI coding/` 目录下。每个对话的产出物放在同一个文件夹中，文件夹命名格式为 `YYYYMMDD-简短主题描述`（如 `20260508-需求分析`）。每次新对话开始产出时，创建文件夹并告知用户路径。
- **Git 管理**：`04-AI coding` 目录已用 git 管理（纯本地，不 push 远程）。每次对话产出完成后自动 commit，commit message 描述本次产出内容。
- **CHANGELOG 规则**：每个项目对话的产出文件夹中维护一个 `CHANGELOG.md`，每次修改记录：版本号（v0.1, v0.2...）、修改内容、修改原因。首次创建产出时初始化，后续每次修改同步更新。

## 文档产出规则
- **需求/规划类文档**：必须同时生成本地 HTML 文件 + 如流知识库文档
- **如流文档规则**：只发布到 yuhuiyan 的知识库；文档标题加「草稿-」前缀；不加封面页

## 工具使用偏好
- **Skill 编写**：默认使用 skill-creator 专业 Skill，不手动写
- **会议纪要获取**：先用 enterprise-search → meeting_search.py 定位会议，再用 calendar-meeting 获取 ASR/AIGC 内容

## Project Context
- Baidu Drive Skill 核心定位：记忆存储 + 私域技能交付
- 记忆功能已基本完成，重点优化交付能力
- 优先级：永久文件交付 > 技能批量交付（一键复制skill工作环境）
- 验证路径：团队内部验证 → 对外推广
