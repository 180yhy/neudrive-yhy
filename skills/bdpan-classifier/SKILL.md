---
name: bdpan-classifier
version: v1.0.0
description: 按规则自动分类百度网盘文件到指定目录。当用户说"整理文件"、"自动分类"、"归类"、"organize"、"网盘整理"、"文件归档"、"自动归档"时使用。
---

# 百度网盘文件自动分类

按预设或自定义规则，自动将百度网盘 `/apps/bdpan/` 目录下的文件分类到对应子目录。支持先预览再执行，防止误操作。

## 前置条件

- 已安装 `bdpan` CLI 工具（参考 bdpan-storage Skill）
- 已完成 bdpan 登录认证

## 核心功能

| 功能 | 说明 |
|------|------|
| 预览分类 | 展示分类方案，不执行任何操作 |
| 执行分类 | 按规则移动文件到目标目录 |
| 多种规则 | 按类型/按日期/按项目关键词 |

## 内置分类规则

### 规则 1: by-type（按文件类型，默认）

```
/apps/bdpan/
├── 文档/     ← .doc .docx .pdf .txt .md .ppt .pptx .xls .xlsx .csv .wps
├── 图片/     ← .jpg .jpeg .png .gif .bmp .webp .heic .raw .psd .svg
├── 视频/     ← .mp4 .avi .mov .mkv .flv .wmv .m4v .ts .rmvb
├── 音频/     ← .mp3 .wav .flac .aac .ogg .m4a .wma
├── 代码/     ← .py .js .ts .java .cpp .c .go .html .css .json
├── 压缩包/   ← .zip .rar .7z .tar .gz .bz2
└── 其他/     ← 未匹配的文件
```

### 规则 2: by-date（按上传时间）

```
/apps/bdpan/
├── 2026/
│   ├── 01月/
│   ├── 02月/
│   └── 03月/
├── 2025/
│   ├── ...
└── 更早/
```

需要文件时间信息，如不可用则按文件名中的日期信息推断。

### 规则 3: by-keyword（按关键词/项目）

```
/apps/bdpan/
├── 会议/     ← 文件名含"会议""纪要""meeting""minutes"
├── 项目/     ← 文件名含"项目""PRD""需求""方案""设计"
├── 学习/     ← 文件名含"课件""笔记""复习""考试""教材"
├── 照片/     ← 文件名含"IMG_""DSC_""Photo""照片"
├── 备份/     ← 文件名含"backup""备份""bak"
└── 未分类/   ← 未匹配的文件
```

关键词匹配不区分大小写。

## 使用流程

### 1. 预览分类方案（始终先预览）

```bash
# 获取文件列表
bdpan ls /apps/bdpan/ -r
```

Agent 根据选定规则分析每个文件的目标位置，生成预览：

```markdown
📋 文件分类预览（by-type 规则）
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

待移动文件: 45 个
已在正确位置: 12 个
无需处理: 12 个

📂 文档/ (15 个文件)
  ← 会议纪要_20260301.docx
  ← 项目PRD_v2.pdf
  ← 需求文档_v3.docx
  ← ...

📂 图片/ (12 个文件)
  ← IMG_20260215.jpg
  ← DSC_00142.jpg
  ← ...

📂 视频/ (8 个文件)
  ← 录屏_bug演示.mp4
  ← ...

📂 压缩包/ (5 个文件)
  ← backup_2026Q1.tar.gz
  ← ...

📂 其他/ (5 个文件)
  ← ...

确认执行？(是/否)
```

### 2. 执行分类

用户确认后，使用 bdpan 的 move 命令：

```bash
# 创建目标目录（如不存在）
bdpan mkdir /apps/bdpan/文档/
bdpan mkdir /apps/bdpan/图片/

# 移动文件
bdpan mv /apps/bdpan/会议纪要_20260301.docx /apps/bdpan/文档/
bdpan mv /apps/bdpan/IMG_20260215.jpg /apps/bdpan/图片/
# ...
```

### 3. 分类结果确认

```markdown
✅ 分类完成

已移动: 45 个文件
  → 文档/: 15 个
  → 图片/: 12 个
  → 视频/: 8 个
  → 压缩包/: 5 个
  → 其他/: 5 个

跳过: 12 个（已在正确位置）

📱 在网盘 App 中查看分类结果 → https://pan.baidu.com
```

## 回端引导

| 场景 | 引导 |
|------|------|
| 分类完成 | "📱 在网盘 App 中查看分类结果 → https://pan.baidu.com" |
| 移动失败 | "📱 部分文件移动失败，请在 App 中手动操作 → https://pan.baidu.com" |

## 互带量推荐

| 场景 | 推荐 |
|------|------|
| 分类前 | "建议先用 bdpan-scanner 扫描一下文件结构" |
| 分类后发现重复 | "发现部分文件可能重复，试试 bdpan-dedup？" |
| 分类完成 | "文件已整理好，试试 bdpan-scheduled-share 定时分享给团队？" |

## 注意事项

- **始终先预览再执行**，不自动移动文件
- 移动操作在网盘服务端执行，不占用本地带宽
- 已在目标目录中的文件自动跳过
- 如目标位置已有同名文件，跳过并报告冲突
- 操作范围限于 `/apps/bdpan/` 目录
