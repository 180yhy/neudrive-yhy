#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
轮询协调卡片反馈脚本（阶段三 - 子 Agent 执行）
读取 send_card.py 输出的卡片信息，轮询等待反馈，输出原始反馈文本。

本脚本只负责 I/O（调 API、收集数据），不做任何语义理解。
意图识别和汇总由子 agent（LLM）完成。

使用方法：
    python3 scripts/poll_card.py \
        --cards_file /tmp/coordination_cards.json \
        --username wangwu \
        --max_wait 600

退出码：
    0 = 全部已响应
    1 = 错误（token 失效、文件不存在等）
    2 = 存在未响应人员（子 Agent 应将此情况纳入汇总报告）

设计说明：
    此脚本由子 agent 执行（主 agent 通过 sessions_spawn 启动子 agent）。
    子 agent 拿到输出后，用 LLM 自身能力对 raw_response 做意图识别和汇总，
    完成后自动返回给主 Agent，由主 Agent 转发给用户。
"""

import argparse
import json
import sys
import time
import urllib3
from typing import List, Dict, Optional
from pathlib import Path

# 禁用 SSL 警告（内网环境证书验证问题）
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

try:
    import requests
except ImportError:
    print("Error: requests module is required. Install with: pip install requests")
    sys.exit(1)


# ============================================================
# 常量配置
# ============================================================

BASE_URL = "https://apigo.baidu-int.com/meeting-agent/ai-meeting/openClaw"
POLL_INTERVAL = 3  # 轮询间隔（秒）


# ============================================================
# Token 获取函数（从缓存读取）
# ============================================================

def get_token_from_cache(username: str) -> Optional[str]:
    """从缓存读取 token（由 get-ugate-token 技能维护，永久有效）"""
    cache_dir = Path.home() / ".config" / "uuap"
    cache_file = cache_dir / f".eac_ugate_token_{username}"

    if not cache_file.exists():
        return None

    try:
        with open(cache_file, 'r') as f:
            data = json.load(f)
        return data.get('token') or data.get('ugate_token')
    except (json.JSONDecodeError, KeyError):
        return None


# ============================================================
# 卡片状态查询
# ============================================================

def query_card_status(token: str, msg_id: str) -> Dict:
    """查询卡片状态"""
    url = f"{BASE_URL}/v1/workcard/status"
    headers = {"ugate-token": token}
    params = {"msgId": msg_id}

    try:
        response = requests.get(url, params=params, headers=headers, timeout=30, verify=False)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        return {"code": 500, "message": f"查询卡片状态失败: {str(e)}", "data": None}


# ============================================================
# 主函数
# ============================================================

def main():
    """主函数：解析参数并执行轮询"""
    parser = argparse.ArgumentParser(
        description="轮询协调卡片反馈（阶段二 - 纯数据收集）",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    parser.add_argument("--cards_file", required=True,
                       help="卡片信息文件路径（send_card.py 输出的 JSON 文件）")
    parser.add_argument("--username", "-u", required=True,
                       help="当前操作用户名（邮箱前缀格式，用于获取 token 认证）")
    parser.add_argument("--max_wait", type=int, default=3600,
                       help="最大等待时间（秒，默认：3600，即1小时）")
    args = parser.parse_args()

    # 读取卡片信息文件
    cards_path = Path(args.cards_file)
    if not cards_path.exists():
        print(f"错误: 卡片信息文件不存在: {args.cards_file}")
        sys.exit(1)

    try:
        with open(cards_path, 'r', encoding='utf-8') as f:
            cards_data = json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        print(f"错误: 读取卡片信息文件失败: {e}")
        sys.exit(1)

    cards_sent = cards_data.get("cards_sent", [])
    if not cards_sent:
        print("错误: 卡片信息文件中没有已发送的卡片")
        sys.exit(1)

    meeting_subject = cards_data.get("meeting_subject", "")
    meeting_time = cards_data.get("meeting_time", "")

    # 获取 Token
    token = get_token_from_cache(args.username)
    if not token:
        print("✗ ugate-token 已失效或不存在")
        print(f"请重新获取 token：get-ugate-token --username {args.username}")
        sys.exit(1)

    print(f"\n⏳ 开始轮询协调卡片反馈", file=sys.stderr)
    print(f"会议主题: {meeting_subject}", file=sys.stderr)
    print(f"会议时间: {meeting_time}", file=sys.stderr)
    print(f"等待人数: {len(cards_sent)}", file=sys.stderr)
    print(f"最大等待: {args.max_wait}秒 ({args.max_wait // 60}分钟)", file=sys.stderr)

    # 构建追踪状态
    tracking = {}
    for card in cards_sent:
        tracking[card["msg_id"]] = {
            "email": card["email"],
            "username": card["username"],
            "name": card.get("name", card["username"]),
            "status": "SENT",
            "raw_response": None
        }

    # 轮询
    start_time = time.time()
    print(f"\n等待反馈中（每{POLL_INTERVAL}秒查询一次）...\n", file=sys.stderr)

    while time.time() - start_time < args.max_wait:
        all_done = True

        for msg_id, info in tracking.items():
            if info["status"] in ["RESPONDED", "TIMEOUT"]:
                continue

            result = query_card_status(token, msg_id)

            # 检查 token 是否失效
            if result.get("code") == 401:
                print(f"\n✗ ugate-token 已过期！请重新获取 token。", file=sys.stderr)
                print(f"  get-ugate-token --username {args.username}", file=sys.stderr)
                sys.exit(1)

            if result.get("code") == 200:
                data = result.get("data", {})
                status = data.get("cardStatus")
                selected_option = data.get("selectedOptionName")

                if status == "RESPONDED" or selected_option:
                    info["status"] = "RESPONDED"
                    info["raw_response"] = selected_option
                    print(f"  ✓ 收到反馈: {info['name']} → \"{selected_option}\"", file=sys.stderr)
                elif status == "TIMEOUT":
                    info["status"] = "TIMEOUT"
                    print(f"  ✗ 卡片超时: {info['name']}", file=sys.stderr)
                else:
                    all_done = False
            else:
                all_done = False

        if all_done:
            break

        elapsed = int(time.time() - start_time)
        responded = sum(1 for v in tracking.values() if v["status"] == "RESPONDED")
        total = len(tracking)

        # 每30秒打印一次进度
        if elapsed % 30 < POLL_INTERVAL:
            print(f"  [{elapsed}s] 已反馈: {responded}/{total}", file=sys.stderr)

        time.sleep(POLL_INTERVAL)

    # 标记超时未响应
    for msg_id, info in tracking.items():
        if info["status"] == "SENT":
            info["status"] = "TIMEOUT"

    # 汇总结果（纯数据，不含意图判断）
    feedbacks = []
    pending_cards = []

    for msg_id, info in tracking.items():
        feedback = {
            "msg_id": msg_id,
            "email": info["email"],
            "username": info["username"],
            "name": info["name"],
            "status": "responded" if info["status"] == "RESPONDED" else "timeout",
            "raw_response": info["raw_response"]
        }
        feedbacks.append(feedback)

        if info["status"] == "TIMEOUT":
            pending_cards.append({
                "msg_id": msg_id,
                "email": info["email"],
                "username": info["username"],
                "name": info["name"]
            })

    responded_count = len(feedbacks) - len(pending_cards)
    timeout_count = len(pending_cards)

    # 输出精简 JSON 结果到 stdout（仅 JSON，无其他文本）
    stdout_feedbacks = []
    for fb in feedbacks:
        stdout_feedbacks.append({
            "name": fb["name"],
            "status": fb["status"],
            "raw_response": fb["raw_response"]
        })

    stdout_output = {
        "success": True,
        "all_responded": timeout_count == 0,
        "feedbacks": stdout_feedbacks,
    }

    # 将完整结果写回文件（供内部使用）
    full_output = {
        "success": True,
        "all_responded": timeout_count == 0,
        "meeting_subject": meeting_subject,
        "meeting_time": meeting_time,
        "feedbacks": feedbacks,
        "pending_cards": pending_cards,
        "summary": {
            "total": len(feedbacks),
            "responded": responded_count,
            "timeout": timeout_count
        }
    }
    cards_data["poll_results"] = full_output
    with open(cards_path, 'w', encoding='utf-8') as f:
        json.dump(cards_data, f, ensure_ascii=False, indent=2)

    print(json.dumps(stdout_output, ensure_ascii=False, indent=2))

    # 退出码
    if timeout_count > 0:
        print(f"⚠️ 有 {timeout_count} 人未响应", file=sys.stderr)
        sys.exit(2)
    else:
        print(f"✓ 所有人已响应", file=sys.stderr)
        sys.exit(0)


if __name__ == "__main__":
    main()
