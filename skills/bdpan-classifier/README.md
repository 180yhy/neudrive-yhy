# bdpan-classifier

百度网盘文件自动分类工具 — 按规则将文件自动归类到对应目录。

## 安装

依赖 `bdpan` CLI，需先安装 bdpan-storage Skill 并登录。

## 使用

- "帮我整理一下网盘"
- "把文件自动分类"
- "按类型归档网盘文件"

## 内置规则

- **by-type**（默认）：按文件类型分类（文档/图片/视频/音频/代码/压缩包）
- **by-date**：按日期分类（年/月）
- **by-keyword**：按关键词分类（会议/项目/学习/照片/备份）

## 相关 Skill

- [bdpan-storage](../bdpan-storage/) — 上传/下载/分享
- [bdpan-scanner](../bdpan-scanner/) — 文件扫描
- [bdpan-dedup](../bdpan-dedup/) — 重复文件检测
