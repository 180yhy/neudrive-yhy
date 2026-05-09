# user-preference — 联系人偏好管理

**核心用途**：持久化保存用户的常用联系人选择，避免每次重名时重复确认。

**存储位置**：`{skill_root}/assets/preferences/{username}.json`（脚本自动推导路径，返回值含 `prefs_file` 字段可验证）

## 调用时机

| 时机 | 操作 |
|------|------|
| query-email 返回多结果时 | `--action read`，检查是否有偏好 |
| 用户回复含「序号」+「默认/以后默认/记住」（如 `张三1+默认是他`） | `--action write`，写入偏好 |
| 用户说「取消 XX 的默认」 | `--action delete`，删除偏好 |

## [必填] 参数

| 参数 | 必填 | 格式 | 来源 |
|-----|------|------|------|
| `action` | 是 | "read" / "write" / "delete" | 操作类型 |
| `username` | 是 | 邮箱前缀 | 当前操作用户 |
| `display_name` | 否 | 联系人姓名 | 偏好键（read/delete 必填，单人 write 必填） |
| `email` | 否 | 邮箱 | 单人 write 时必填 |
| `department` | 否 | 部门名称 | 单人 write 时可选 |
| `display_names` | 否 | 逗号分隔姓名 | 批量 write 时使用（如 "张三,李四"） |
| `emails` | 否 | 逗号分隔邮箱 | 批量 write 时使用，与 display_names 顺序对应 |

### read 示例

```bash
python3 scripts/user_preferences.py \
    --action read \
    --display_name "张三" \
    --username "wangwu"
```

返回（命中）：`{"found": true, "email": "zhangsan01@baidu.com", "name": "张三", "department": "...", "prefs_file": "..."}`

返回（未命中）：`{"found": false, "prefs_file": "..."}`

### write 示例

```bash
python3 scripts/user_preferences.py \
    --action write \
    --display_name "张三" \
    --email "zhangsan01@baidu.com" \
    --department "搜索架构部" \
    --username "wangwu"
```

返回：`{"success": true, "prefs_file": "..."}`

### delete 示例

```bash
python3 scripts/user_preferences.py \
    --action delete \
    --display_name "张三" \
    --username "wangwu"
```

## 输出模板

无（偏好操作为内部流程，write/delete 成功后继续正常流程即可）
