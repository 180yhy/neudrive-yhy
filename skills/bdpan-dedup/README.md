# bdpan-dedup

百度网盘重复文件检测工具 — 扫描重复文件，安全清理释放空间。

## 安装

依赖 `bdpan` CLI，需先安装 bdpan-storage Skill 并登录。清理功能需 bdpan-storage v1.2+。

## 使用

- "查一下网盘里有没有重复文件"
- "网盘去重"
- "清理重复文件"

## 检测策略

- **Level 1**：同名同扩展名，不同路径 → 高度疑似
- **Level 2**：文件名仅序号/副本后缀不同 → 疑似副本
- **Level 3**：名称高度相似 → 需人工确认

## 相关 Skill

- [bdpan-storage](../bdpan-storage/) — 上传/下载/分享/删除
- [bdpan-scanner](../bdpan-scanner/) — 文件扫描
- [bdpan-classifier](../bdpan-classifier/) — 文件分类
