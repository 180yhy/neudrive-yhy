#!/usr/bin/env python3
"""
PM 决策处理器

当 PM 通过如流回复 A/B/C 决策后，自动：
1. 在 iCafe 卡片上发布评论
2. 通过 PMFlow 通知提出人（可选）

使用方式：
    python3 pm_decision.py --card netdisk-DI-13155 --decision B
    python3 pm_decision.py --card 13155 --decision A
    python3 pm_decision.py --card 13155 --decision C --reason "需求不明确"

决策说明：
    A - 接，本期排入（卡片进入 PRD 撰写）
    B - 暂缓，纳入待排期池（每双周提醒重评估）
    C - 不接（通知提出人，附原因）
"""

import os
import sys
import argparse

# 添加路径
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ICAFE_SKILL_DIR = os.path.expanduser("~/.claude/skills/icafe-card-assistant/scripts")
sys.path.insert(0, SCRIPT_DIR)
sys.path.insert(0, ICAFE_SKILL_DIR)

from icafe_client import ICafeClient, ICafeConfig
from ruliu_bot import send_message

SPACE_ID = "netdisk-DI"

# 决策对应的评论模板
DECISION_TEMPLATES = {
    "A": "【PMFlow】PM 决策：A-接收，本期排入。PRD 撰写中，请运行 /prd-agent 生成 PRD。",
    "B": "【PMFlow】PM 决策：B-暂缓，已纳入待排期池。每双周提醒重评估。",
    "C": "【PMFlow】PM 决策：C-不接。原因：{reason}",
}


def handle_decision(card_sequence, decision, reason=None):
    """处理 PM 决策"""
    decision = decision.upper()
    if decision not in ("A", "B", "C"):
        print(f"错误: 无效决策 '{decision}'，只支持 A/B/C")
        sys.exit(1)

    # 构建评论内容
    if decision == "C" and not reason:
        reason = "暂不处理"
    comment = DECISION_TEMPLATES[decision].format(reason=reason or "")

    # 发布 iCafe 评论
    config = ICafeConfig()
    client = ICafeClient(config)

    print(f"[Decision] 卡片 {SPACE_ID}-{card_sequence}，决策：{decision}")
    print(f"[Decision] 评论内容：{comment}")

    result = client.create_card_comment(SPACE_ID, str(card_sequence), comment)

    if result.get("status") == 200:
        comment_id = result.get("commentMsg", {}).get("id", "")
        print(f"[Decision] 评论成功! ID={comment_id}")

        # 如果是 C（不接），通知提出人
        if decision == "C":
            # 获取卡片信息找到提出人
            try:
                card_info = client.get_card_detail(SPACE_ID, str(card_sequence))
                creator = card_info.get("createdUser", {}).get("username", "")
                if creator:
                    notify_msg = (
                        f"📌 需求反馈通知\n"
                        f"您提出的需求 {SPACE_ID}-{card_sequence} 暂不排入。\n"
                        f"原因：{reason}\n"
                        f"如有疑问请联系 PM。"
                    )
                    send_message(creator, msg_type="text", content=notify_msg)
                    print(f"[Decision] 已通知提出人 {creator}")
            except Exception as e:
                print(f"[Decision] 通知提出人失败: {e}")

        return True
    else:
        print(f"[Decision] 评论失败: {result}")
        return False


def main():
    parser = argparse.ArgumentParser(description="PM 决策处理器")
    parser.add_argument("--card", required=True, help="卡片编号 (如 13155 或 netdisk-DI-13155)")
    parser.add_argument("--decision", required=True, help="决策: A(接) / B(暂缓) / C(不接)")
    parser.add_argument("--reason", help="不接的原因 (仅 C 需要)")

    args = parser.parse_args()

    # 解析卡片编号
    card_seq = args.card
    if "-" in card_seq:
        card_seq = card_seq.split("-")[-1]

    handle_decision(card_seq, args.decision, args.reason)


if __name__ == "__main__":
    main()
