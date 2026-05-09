# 分类规则详细说明

## by-type（按文件类型）

默认规则。根据文件扩展名将文件移动到对应类型目录。

| 目标目录 | 匹配扩展名 |
|---------|-----------|
| 文档/ | .doc .docx .pdf .txt .md .ppt .pptx .xls .xlsx .csv .wps .rtf .odt |
| 图片/ | .jpg .jpeg .png .gif .bmp .webp .heic .raw .psd .svg .tiff |
| 视频/ | .mp4 .avi .mov .mkv .flv .wmv .m4v .ts .rmvb .webm |
| 音频/ | .mp3 .wav .flac .aac .ogg .m4a .wma .ape |
| 代码/ | .py .js .ts .java .cpp .c .go .rs .html .css .json .xml .yaml .sh .sql |
| 压缩包/ | .zip .rar .7z .tar .gz .bz2 .xz .dmg .iso |
| 其他/ | 未匹配的文件 |

## by-date（按日期）

根据文件名中的日期信息或文件上传时间进行分类。

日期提取优先级：
1. 文件名中的日期模式（如 `20260301`、`2026-03-01`、`2026_03_01`）
2. 文件上传时间（如 API 返回）
3. 无法确定日期的归入 `未分类/`

目录结构：`年份/月份/`

## by-keyword（按关键词）

根据文件名中的关键词进行分类。

| 目标目录 | 匹配关键词（不区分大小写） |
|---------|------------------------|
| 会议/ | 会议、纪要、meeting、minutes |
| 项目/ | 项目、PRD、需求、方案、设计、spec、design |
| 学习/ | 课件、笔记、复习、考试、教材、lecture、作业、homework |
| 照片/ | IMG_、DSC_、DCIM、Photo、照片 |
| 备份/ | backup、备份、bak、副本 |
| 未分类/ | 未匹配的文件 |

## 冲突处理

- 目标位置已有同名文件 → **跳过**，报告冲突
- 文件已在正确目录 → **跳过**，不重复移动
- 一个文件匹配多条规则 → **第一条匹配的规则生效**
