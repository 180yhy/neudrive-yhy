#!/usr/bin/env python3
"""
iCafe 新 Feature 卡片检测器

定时检测 NETDISK-OPEN 空间中新建的 Feature 卡片，
发现后通过 PMFlow 机器人通知 PM。

使用方式：
    python3 detect_new_cards.py

依赖：
    - icafe_client.py (from icafe-card-assistant skill)
    - ruliu_bot.py (PMFlow 机器人)
"""

import os
import sys
import json
import time
from datetime import datetime

# 添加路径
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ICAFE_SKILL_DIR = os.path.expanduser("~/.claude/skills/icafe-card-assistant/scripts")
sys.path.insert(0, SCRIPT_DIR)
sys.path.insert(0, ICAFE_SKILL_DIR)

from icafe_client import ICafeClient, ICafeConfig
from ruliu_bot import send_message, get_app_access_token

# ========== 配置 ==========

SPACE_ID = "netdisk-DI"
PM_USER_ID = "yuhuiyan"
CARD_TYPE_FILTER = "Feature"  # 只检测 Feature 类型

# 已通知卡片记录文件（避免重复通知）
NOTIFIED_FILE = os.path.join(SCRIPT_DIR, ".notified_cards.json")


def load_notified():
    """加载已通知的卡片列表"""
    if os.path.exists(NOTIFIED_FILE):
        with open(NOTIFIED_FILE, "r") as f:
            return json.load(f)
    return {"cards": [], "last_check": None}


def save_notified(data):
    """保存已通知的卡片列表"""
    with open(NOTIFIED_FILE, "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def detect_new_feature_cards():
    """检测最近创建的 Feature 卡片"""
    config = ICafeConfig()
    client = ICafeClient(config)

    # 查询 Feature 卡片（按创建时间倒序，取最近20条）
    # 不使用日期过滤（iCafe API 不支持日期 IQL），依赖 dedup 机制避免重复通知
    iql = f"类型 = {CARD_TYPE_FILTER}"

    print(f"[Detect] 查询 {SPACE_ID}: {iql}")

    try:
        result = client.query_cards(
            space_id=SPACE_ID,
            iql=iql,
            is_desc=True,
            order="创建时间",
            max_records=20
        )
    except Exception as e:
        print(f"[Detect] iCafe 查询失败: {e}")
        return []

    cards = result.get("cards", result.get("data", {}).get("cards", []))
    if not cards:
        # 尝试其他返回格式
        if isinstance(result, list):
            cards = result
        elif "content" in result:
            cards = result["content"]

    print(f"[Detect] 查询到 {len(cards)} 张 Feature 卡片")
    return cards


def notify_new_cards(new_cards):
    """通知 PM 有新卡片"""
    for card in new_cards:
        title = card.get("title", "未知标题")
        sequence = card.get("sequence", "")
        creator = card.get("createdUser", {})
        creator_name = creator.get("name", creator.get("username", "未知"))
        created_time = card.get("createdTime", "")

        icafe_url = f"https://console.cloud.baidu-int.com/devops/icafe/issue/{SPACE_ID}/{sequence}"

        msg = (
            f"📋 新需求待判定\n"
            f"标题：{title}\n"
            f"创建人：{creator_name}\n"
            f"编号：{SPACE_ID}-{sequence}\n"
            f"链接：{icafe_url}\n\n"
            f"请确认：A.接，本期排入 / B.暂缓 / C.不接+原因"
        )

        print(f"[Notify] 通知 PM: {title} ({SPACE_ID}-{sequence})")
        send_message(PM_USER_ID, msg_type="text", content=msg)


def main():
    """主检测逻辑"""
    notified_data = load_notified()
    notified_ids = set(notified_data["cards"])

    # 检测新卡片
    cards = detect_new_feature_cards()

    # 过滤出未通知的
    new_cards = []
    for card in cards:
        card_id = str(card.get("sequence", card.get("id", "")))
        if card_id and card_id not in notified_ids:
            new_cards.append(card)
            notified_ids.add(card_id)

    if new_cards:
        print(f"[Detect] 发现 {len(new_cards)} 张新 Feature 卡片，正在通知 PM...")
        notify_new_cards(new_cards)

        # 更新已通知记录（只保留最近100条）
        notified_data["cards"] = list(notified_ids)[-100:]
        notified_data["last_check"] = datetime.now().isoformat()
        save_notified(notified_data)
    else:
        print(f"[Detect] 无新卡片")
        notified_data["last_check"] = datetime.now().isoformat()
        save_notified(notified_data)


if __name__ == "__main__":
    main()
