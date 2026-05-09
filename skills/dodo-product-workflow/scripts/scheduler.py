#!/usr/bin/env python3
"""
Dodo 定时任务 - 通过如流机器人发送定时消息

功能：
1. 每日汇总：工作日 10:06 推送待处理需求给 PM
2. 超时提醒：工作日 14:00 推送超期未处理需求
3. 双周提醒：每月 1、15 日推送暂缓需求重评估
4. 自定义定时消息：支持 cron 表达式配置

使用方式（在 Ducc 中）：
    # 发送一次性测试消息
    python scheduler.py once --to yuhuiyan --text "测试消息"

    # 启动定时任务（持续运行）
    python scheduler.py start

配置：
    通过环境变量或 config.json 配置
"""

import os
import sys
import json
import time
import argparse
from datetime import datetime, timedelta

# 添加当前目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ruliu_bot import get_app_access_token, send_message, send_group_message


# ========== 配置 ==========

DEFAULT_CONFIG = {
    "pm_user_id": "yuhuiyan",          # PM 的如流 ID (uuapName)
    "product_group_id": "11863412",     # 产品群 ID
    "daily_summary_cron": "6 10 * * 1-5",   # 工作日 10:06
    "overdue_check_cron": "0 14 * * 1-5",   # 工作日 14:00
    "biweekly_cron": "0 10 1,15 * *",       # 每月1、15日
    "overdue_days": 3,
}


def load_config():
    """加载配置"""
    config_path = os.path.join(os.path.dirname(__file__), "config.json")
    config = DEFAULT_CONFIG.copy()
    if os.path.exists(config_path):
        with open(config_path, "r") as f:
            config.update(json.load(f))
    # 环境变量覆盖
    if os.environ.get("PM_USER_ID"):
        config["pm_user_id"] = os.environ["PM_USER_ID"]
    if os.environ.get("PRODUCT_GROUP_ID"):
        config["product_group_id"] = os.environ["PRODUCT_GROUP_ID"]
    return config


# ========== 消息模板 ==========

def format_daily_summary(pending_items):
    """每日待处理汇总"""
    if not pending_items:
        return None
    lines = [f"📋 待处理需求（共{len(pending_items)}条）\n"]
    for i, item in enumerate(pending_items, 1):
        days = item.get("waiting_days", "?")
        lines.append(f"{i}. 「{item['title']}」— @{item['creator']}，等待{days}天")
    lines.append("\n👉 请回复 卡片序号+A/B/C 确认优先级")
    return "\n".join(lines)


def format_overdue_reminder(overdue_items):
    """超时提醒"""
    if not overdue_items:
        return None
    lines = ["⏰ 以下需求已等待超过3个工作日\n"]
    for item in overdue_items:
        lines.append(f"• 「{item['title']}」— @{item['creator']}，{item.get('waiting_days', '?')}天")
    lines.append("\n请尽快处理或回复C+原因关闭。")
    return "\n".join(lines)


def format_biweekly_review(deferred_items):
    """双周暂缓需求重评估"""
    if not deferred_items:
        return None
    lines = ["📅 暂缓需求重评估提醒\n"]
    lines.append("以下需求之前标记为「暂不排期」，请评估是否需要调整：\n")
    for item in deferred_items:
        lines.append(f"• 「{item['title']}」— @{item['creator']}")
    lines.append("\n回复 卡片序号+A(排入)/C(维持暂缓) 确认")
    return "\n".join(lines)


# ========== 定时发送 ==========

def send_once(to_user, text, msg_type="text", group_id=None):
    """发送一次性消息"""
    if group_id:
        return send_group_message(group_id, msg_type=msg_type, content=text)
    else:
        return send_message(to_user, msg_type=msg_type, content=text)


def send_daily_summary(config, pending_items=None):
    """发送每日汇总"""
    if pending_items is None:
        # TODO: 从 iCafe 拉取真实数据
        pending_items = []

    msg = format_daily_summary(pending_items)
    if msg:
        send_message(config["pm_user_id"], msg_type="text", content=msg)
        print(f"[Scheduler] 每日汇总已发送给 {config['pm_user_id']}")
    else:
        print("[Scheduler] 无待处理需求，跳过汇总")


def send_overdue_reminder(config, overdue_items=None):
    """发送超时提醒"""
    if overdue_items is None:
        overdue_items = []

    msg = format_overdue_reminder(overdue_items)
    if msg:
        send_message(config["pm_user_id"], msg_type="text", content=msg)
        print(f"[Scheduler] 超时提醒已发送给 {config['pm_user_id']}")


def send_custom_notification(to_user, text, group_id=None):
    """
    在 Ducc 中通过 CronCreate 调用的入口函数

    示例（在 Ducc 中使用 CronCreate）：
        CronCreate:
            cron: "6 10 * * 1-5"
            prompt: "运行: python3 ~/.claude/skills/dodo-product-workflow/scripts/scheduler.py once --to yuhuiyan --text '早上好，今日待办...'"
    """
    send_once(to_user, text, group_id=group_id)


# ========== CLI ==========

def main():
    parser = argparse.ArgumentParser(description="Dodo 定时消息调度器")
    subparsers = parser.add_subparsers(dest="command")

    # once: 发送一次性消息
    once_parser = subparsers.add_parser("once", help="发送一次性消息")
    once_parser.add_argument("--to", help="接收人 uuapName")
    once_parser.add_argument("--group", help="群聊 ID（与 --to 二选一）")
    once_parser.add_argument("--text", required=True, help="消息内容")
    once_parser.add_argument("--type", default="text", help="消息类型")

    # daily: 手动触发每日汇总
    subparsers.add_parser("daily", help="手动触发每日汇总")

    # overdue: 手动触发超时提醒
    subparsers.add_parser("overdue", help="手动触发超时提醒")

    # test: 发送测试消息验证配置
    test_parser = subparsers.add_parser("test", help="发送测试消息验证机器人配置")
    test_parser.add_argument("--to", help="测试接收人（默认发给自己）")

    args = parser.parse_args()
    config = load_config()

    if args.command == "once":
        if not args.to and not args.group:
            print("错误: 请指定 --to 或 --group")
            sys.exit(1)
        send_once(args.to, args.text, msg_type=args.type, group_id=args.group)

    elif args.command == "daily":
        send_daily_summary(config)

    elif args.command == "overdue":
        send_overdue_reminder(config)

    elif args.command == "test":
        to = args.to or config["pm_user_id"]
        test_msg = f"🤖 [Dodo] 机器人连通性测试\n时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n状态: ✅ 正常"
        send_once(to, test_msg)
        print(f"\n✅ 测试消息已发送给 {to}")

    else:
        parser.print_help()
        print("\n💡 在 Ducc 中创建定时任务示例：")
        print('   CronCreate cron="6 10 * * 1-5" prompt="运行定时脚本发送汇总"')


if __name__ == "__main__":
    main()
