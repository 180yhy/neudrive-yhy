---
name: bdpan-dedup
version: v1.0.0
description: 检测百度网盘中的重复文件，提供清理建议。当用户说"查重"、"重复文件"、"清理重复"、"dedup"、"去重"、"找重复"、"网盘去重"时使用。
---

# 百度网盘重复文件检测

检测百度网盘 `/apps/bdpan/` 目录中的重复文件，生成去重报告，并提供安全的清理方案（通过回收站软删除）。

## 前置条件

- 已安装 `bdpan` CLI 工具（参考 bdpan-storage Skill）
- 已完成 bdpan 登录认证
- 清理功能依赖 bdpan-storage v1.2+（软删除/回收站）

## 核心功能

| 功能 | 说明 |
|------|------|
| 重复检测 | 扫描并识别重复文件 |
| 去重报告 | 生成详细的重复文件报告 |
| 清理预览 | 预览清理方案（不执行） |
| 安全清理 | 将重复文件移入回收站（可恢复） |

## 重复检测策略

### Level 1：高度疑似（同名同扩展名，不同路径）

```
/apps/bdpan/文档/项目PRD_v2.pdf
/apps/bdpan/备份/项目PRD_v2.pdf
→ 高度疑似重复
```

### Level 2：疑似副本（文件名仅序号/后缀不同）

```
/apps/bdpan/报告.pdf
/apps/bdpan/报告(1).pdf
/apps/bdpan/报告 - 副本.pdf
→ 疑似副本
```

副本检测正则：
```
原文件名(N).ext
原文件名 - 副本.ext
原文件名 - Copy.ext
原文件名_copy.ext
原文件名 (N).ext
```

### Level 3：可能相关（同扩展名，名称高度相似）

```
/apps/bdpan/会议纪要_0301.docx
/apps/bdpan/会议纪要_0301_final.docx
→ 可能是不同版本，需人工确认
```

## 使用流程

### 1. 扫描重复文件

```bash
# 递归获取所有文件
bdpan ls /apps/bdpan/ -r
```

Agent 在本地分析文件列表，按三个 Level 检测重复。

### 2. 生成去重报告

```markdown
🔍 重复文件检测报告
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📊 检测概览
- 扫描文件数: X
- 发现重复组: X 组
- 涉及文件数: X 个
- 预计可释放空间: 待确认（需文件大小数据）

🔴 高度疑似重复（Level 1）: X 组
┌─ 组 1: 项目PRD_v2.pdf
│  ├── /apps/bdpan/文档/项目PRD_v2.pdf
│  └── /apps/bdpan/备份/项目PRD_v2.pdf  ← 建议清理
│
└─ 组 2: IMG_20260215.jpg
   ├── /apps/bdpan/图片/IMG_20260215.jpg
   └── /apps/bdpan/图片/旅行/IMG_20260215.jpg  ← 建议清理

🟡 疑似副本（Level 2）: X 组
┌─ 组 1: 报告.pdf
│  ├── /apps/bdpan/报告.pdf  ← 保留
│  └── /apps/bdpan/报告(1).pdf  ← 建议清理
│
└─ ...

🟢 可能相关（Level 3，需人工确认）: X 组
└─ ...

💡 清理建议
- Level 1 + Level 2 共 X 个文件可安全清理
- 清理方式: 移入回收站（30 天内可恢复）
- 执行清理请说: "清理重复文件"

📱 在网盘 App 中管理文件 → https://pan.baidu.com
```

### 3. 清理预览

用户确认后，展示将要清理的文件列表：

```
📋 清理预览（未执行）

将移入回收站的文件:
1. /apps/bdpan/备份/项目PRD_v2.pdf
2. /apps/bdpan/报告(1).pdf
3. ...

共 X 个文件

确认执行？(是/否)
```

### 4. 执行清理

用户确认后，使用 bdpan-storage 的 trash 功能（v1.2+）：

```bash
# 将重复文件移入回收站
bdpan trash /apps/bdpan/备份/项目PRD_v2.pdf
bdpan trash /apps/bdpan/报告(1).pdf
```

如 v1.2 未上线，则仅生成报告，提示用户手动清理：

```
⚠️ 自动清理功能需要 bdpan-storage v1.2+（软删除）
请在网盘 App 中手动清理以下文件:
...
📱 打开网盘 App → https://pan.baidu.com
```

## 回端引导

| 场景 | 引导 |
|------|------|
| 报告生成后 | "📱 在网盘 App 中管理文件 → https://pan.baidu.com" |
| 批量清理 | "📱 批量操作请在 App 中完成 → https://pan.baidu.com" |
| 回收站恢复 | "📱 恢复文件请在 App 回收站 → https://pan.baidu.com" |

## 互带量推荐

| 场景 | 推荐 |
|------|------|
| 去重完成后 | "文件已清理，试试 bdpan-classifier 自动归类剩余文件？" |
| 发现大量未整理文件 | "试试 bdpan-scanner 先全面扫描一下？" |

## 注意事项

- 检测阶段为只读操作，不会修改任何文件
- 清理操作使用软删除（回收站），30 天内可恢复
- Level 3 结果仅供参考，不自动清理
- 同名文件不一定是真正重复（内容可能不同），在无法比对文件内容（MD5）时保守处理
