# get-current-time — 获取当前准确时间

[必读] 任何涉及时间的操作，必须先调用本工具。

## 调用方式

```bash
python3 scripts/get_current_time.py
```

## 返回示例

```json
{
    "success": true,
    "current_time": "2026-03-11 14:30:00",
    "weekday": "周三",
    "timestamp": 1710145800,
    "timezone": "Asia/Shanghai",
    "hints": {
        "today": "2026-03-11",
        "tomorrow": "2026-03-12",
        "yesterday": "2026-03-10",
        "this_week_monday": "2026-03-09",
        "this_week_friday": "2026-03-13",
        "next_week_monday": "2026-03-16",
        "next_week_friday": "2026-03-20",
        "next_month_first_day": "2026-04-01",
        "next_month_last_day": "2026-04-30"
    }
}
```

## 字段说明

- `timestamp`：传给所有工具的 `current_timestamp` 参数
- `hints`：日期参数计算基础，用户表述映射规则见 SKILL.md「时间获取规则」

## 输出模板

无（本工具结果由 AI 内部使用，不直接展示给用户）
