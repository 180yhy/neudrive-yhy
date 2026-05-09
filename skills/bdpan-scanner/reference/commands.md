# bdpan-scanner 命令参考

## 依赖命令

bdpan-scanner 基于 `bdpan` CLI 的以下命令实现扫描功能：

### bdpan ls

列出网盘目录内容。

```bash
# 列出根目录
bdpan ls /apps/bdpan/

# 递归列出所有文件
bdpan ls /apps/bdpan/ -r

# 列出指定子目录
bdpan ls /apps/bdpan/文档/
```

**输出格式：**
```
文件名1.pdf
文件名2.jpg
子目录/
```

带 `-r` 参数时递归列出所有层级。

## Agent 实现指引

Agent 收到扫描请求后，按以下步骤执行：

### Step 1: 检查认证状态

```bash
bdpan whoami
```

如未登录，提示用户先完成 bdpan-storage 的登录流程。

### Step 2: 获取文件列表

```bash
bdpan ls /apps/bdpan/ -r
```

### Step 3: 解析和分析

在本地对输出进行分析：

1. **统计文件数和目录数**
2. **按扩展名归类** — 参考 SKILL.md 中的类型映射表
3. **检测疑似重复** — 同名文件出现在不同路径
4. **检测空目录** — 目录下无文件
5. **识别大文件** — 如有文件大小信息

### Step 4: 生成报告

按 SKILL.md 中定义的报告格式输出。

### Step 5: 附带回端引导和 Skill 推荐

根据分析结果添加相应的回端链接和 Skill 推荐。
