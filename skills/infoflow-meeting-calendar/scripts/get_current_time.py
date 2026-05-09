#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
获取当前北京时间

用途：让模型首先调用此脚本获取准确的当前时间，避免模型幻觉导致的时间错误。

返回格式（JSON）：
{
    "success": true,
    "current_time": "2026-03-11 14:30:00",
    "date": "2026-03-11",
    "time": "14:30:00",
    "weekday": "周三",
    "weekday_index": 2,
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
"""

import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo


def get_current_beijing_time():
    """获取当前北京时间"""
    beijing_tz = ZoneInfo("Asia/Shanghai")
    now = datetime.now(beijing_tz)

    weekday_names = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]

    # 计算本周的周一和周五
    today_weekday = now.weekday()  # 0=周一, 6=周日
    this_monday = now - timedelta(days=today_weekday)
    this_friday = this_monday + timedelta(days=4)

    # 计算下周的周一和周五
    next_monday = this_monday + timedelta(days=7)
    next_friday = this_friday + timedelta(days=7)

    # 计算下个月的第一天和最后一天
    if now.month == 12:
        next_month_first = now.replace(year=now.year + 1, month=1, day=1)
    else:
        next_month_first = now.replace(month=now.month + 1, day=1)

    # 下个月最后一天 = 下下个月第一天 - 1天
    if next_month_first.month == 12:
        next_month_last = next_month_first.replace(year=next_month_first.year + 1, month=1, day=1) - timedelta(days=1)
    else:
        next_month_last = next_month_first.replace(month=next_month_first.month + 1, day=1) - timedelta(days=1)

    result = {
        "success": True,
        "current_time": now.strftime("%Y-%m-%d %H:%M:%S"),
        "date": now.strftime("%Y-%m-%d"),
        "time": now.strftime("%H:%M:%S"),
        "weekday": weekday_names[now.weekday()],
        "weekday_index": now.weekday(),
        "timestamp": int(now.timestamp()),
        "timezone": "Asia/Shanghai",
        "hints": {
            "today": now.strftime("%Y-%m-%d"),
            "tomorrow": (now + timedelta(days=1)).strftime("%Y-%m-%d"),
            "yesterday": (now - timedelta(days=1)).strftime("%Y-%m-%d"),
            "this_week_monday": this_monday.strftime("%Y-%m-%d"),
            "this_week_friday": this_friday.strftime("%Y-%m-%d"),
            "next_week_monday": next_monday.strftime("%Y-%m-%d"),
            "next_week_friday": next_friday.strftime("%Y-%m-%d"),
            "next_month_first_day": next_month_first.strftime("%Y-%m-%d"),
            "next_month_last_day": next_month_last.strftime("%Y-%m-%d")
        }
    }

    return result


if __name__ == "__main__":
    result = get_current_beijing_time()
    print(json.dumps(result, ensure_ascii=False, indent=2))
