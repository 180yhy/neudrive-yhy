# bdpan-scanner

百度网盘文件扫描工具 — 扫描网盘文件结构，生成目录树和详细统计报告。

## 安装

本 Skill 依赖 `bdpan` CLI 工具，需先安装 bdpan-storage Skill 并完成登录。

## 使用

在 AI Agent 中直接说：

- "扫描一下我的网盘"
- "看看网盘里有什么文件"
- "生成网盘目录树"
- "网盘文件统计"

## 功能

- **快速概览**：查看文件/目录数量
- **目录树**：生成可视化树状结构
- **详细报告**：文件类型分布、大文件排行、疑似重复检测、空目录发现
- **整理建议**：根据扫描结果推荐适合的整理 Skill

## 相关 Skill

- [bdpan-storage](../bdpan-storage/) — 上传/下载/分享
- [bdpan-dedup](../bdpan-dedup/) — 重复文件检测清理
- [bdpan-classifier](../bdpan-classifier/) — 文件自动分类
