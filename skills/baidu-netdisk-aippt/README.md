# Baidu Netdisk AI PPT

百度网盘 AI PPT 智能生成 Skill。基于百度网盘 APAAS 平台的 AI 创作能力，提供从大纲生成到完整 PPT 制作的端到端解决方案。

## 功能

- **获取 PPT 模板** — 浏览和筛选 300+ 可用主题模板
- **生成 PPT 大纲** — 根据主题关键词智能生成大纲（SSE 流式）
- **生成完整 PPT** — 将大纲转换为精美 PPT 文件（20+ 页）
- **导出 .pptx** — 自动转换为标准 PowerPoint 格式
- **上传分享** — 上传到百度网盘并生成分享链接（需 bdpan-storage）

## 快速开始

### 1. 安装 Skill

```bash
# 将 bdpan-aippt 目录复制到你的 skills 目录
cp -r baidu-netdisk-aippt ~/.claude/skills/
```

### 2. 安装依赖

```bash
pip install python-pptx
```

### 3. 首次使用

对 AI 说 "帮我做一份PPT"，Skill 会自动引导你完成：
1. 配置 APAAS 平台凭据（spacetoken + appid）
2. 选择模板
3. 生成大纲 → 确认 → 生成 PPT
4. 导出 .pptx 文件

### 获取凭据

1. 访问 [百度网盘开放平台](https://pan.baidu.com/apaastobui/developer) 注册应用
2. 获取你的 `appid` 和 `spacetoken`
3. 首次使用时提供给 Skill，会自动保存到 `~/.config/bdpan-aippt/config.json`

## 触发词

中文：生成PPT、做PPT、AI PPT、智能PPT、创建演示文稿、PPT大纲、PPT模板、演讲稿

English: generate PPT, create presentation, make slides, PPT speech

## 文件结构

```
bdpan-aippt/
├── README.md                          # 本文件
├── SKILL.md                           # Skill 核心提示词
└── reference/
    ├── api-reference.md               # APAAS API 接口参考
    ├── authentication.md              # OAuth 2.0 认证流程（备用）
    ├── examples.md                    # 使用示例
    └── export-pptx.py                 # bd_ppt_json → .pptx 导出工具
```

## API 接口

| 接口 | 路径 | 计费 |
|------|------|------|
| 获取模板 | `POST /apaas/v1/aippt/Getppttheme` | 免费 |
| 生成大纲 | `POST /apaas/v1/aippt/generateoutline` | 免费 |
| 生成 PPT | `POST /apaas/v1/aippt/generatepptbyoutline` | **收费** |

## 相关 Skill

| Skill | 说明 |
|-------|------|
| bdpan-storage | 上传/下载/分享文件 |
| bdpan-scanner | 扫描网盘文件结构 |
| bdpan-classifier | 自动分类整理文件 |
| bdpan-dedup | 检测清理重复文件 |

## 文档

- [智能 PPT 接口说明](https://pan.baidu.com/union/doc/Rmef7u4tj)
- [百度网盘开放平台](https://pan.baidu.com/apaastobui/developer)
