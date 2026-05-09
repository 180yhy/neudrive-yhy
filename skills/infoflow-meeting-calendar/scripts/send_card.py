#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
发送协调卡片脚本（阶段一）
向冲突人员发送协调询问卡片，输出卡片信息供 poll_card.py 使用。

使用方法：
    python3 scripts/send_card.py \
        --conflict_emails "zhangsan@baidu.com,lisi@baidu.com" \
        --meeting_time "2026-03-20 14:00-15:00" \
        --meeting_subject "项目评审会议" \
        --organizer_display_name "王五" \
        --username wangwu \
        --recommend_time1 "3月20日 16:00-17:00" \n        --recommend_time1_count 1 \
        --output_file /tmp/coordination_cards.json

依赖：
    需要先调用 get-ugate-token 技能获取 ugate-token

注意：
    此脚本只负责发送卡片，不做轮询等待。
    轮询等待由 poll_card.py 完成（建议在子 agent 中执行）。
"""

import argparse
import json
import sys
import time
import re
import urllib3
from datetime import datetime, timezone, timedelta
from typing import Dict, Optional, Tuple
from pathlib import Path

# 从当前脚本目录导入模块
SCRIPTS_DIR = Path(__file__).parent
sys.path.insert(0, str(SCRIPTS_DIR))

try:
    from version_manager import validate_skill_version, print_version_validation_error
    from utils import log_skill_call
except ImportError:
    print('{"success": false, "error": '
          '"version_manager 模块导入失败，请确保 scripts/version_manager.py 存在"}')
    sys.exit(1)

# 禁用 SSL 警告（内网环境证书验证问题）
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

try:
    import requests
except ImportError:
    print('{"success": false, "error": "requests module is required. Install with: pip install requests"}')
    sys.exit(1)


# ============================================================
# 常量配置
# ============================================================

BASE_URL = "https://apigo.baidu-int.com/meeting-agent/ai-meeting/openClaw"
BEIJING_TZ = timezone(timedelta(hours=8))


# ============================================================
# 时间戳校验函数
# ============================================================

def get_current_beijing_timestamp() -> int:
    """获取当前北京时间戳（秒）"""
    return int(datetime.now(BEIJING_TZ).timestamp())


def validate_timestamp(model_timestamp: int, script_timestamp: int, max_diff_seconds: int = 600) -> None:
    """
    校验模型传入的时间戳与脚本获取的真实时间戳误差

    Args:
        model_timestamp: 模型传入的时间戳
        script_timestamp: 脚本获取的真实时间戳
        max_diff_seconds: 最大允许误差（秒），默认60秒

    Raises:
        SystemExit: 如果误差超过允许范围
    """
    diff = abs(model_timestamp - script_timestamp)
    if diff > max_diff_seconds:
        model_time = datetime.fromtimestamp(model_timestamp, tz=BEIJING_TZ).strftime("%Y-%m-%d %H:%M:%S")
        real_time = datetime.fromtimestamp(script_timestamp, tz=BEIJING_TZ).strftime("%Y-%m-%d %H:%M:%S")
        print(json.dumps({
            "success": False,
            "error": "时间戳校验失败",
            "model_time": model_time,
            "real_time": real_time,
            "diff_seconds": diff,
            "hint": ("请先调用 get_current_time.py 获取真实时间，"
                     "根据返回的 timestamp 和 hints 重新计算所有时间参数后重新执行")
        }, ensure_ascii=False))
        sys.exit(1)


# ============================================================
# 时间解析和校验函数
# ============================================================

def parse_time_range(time_str: str) -> Tuple[datetime, datetime]:
    """
    解析时间范围字符串
    支持格式：
    - "yyyy-MM-dd HH:mm-HH:mm" (会议时间格式)
    - "MM月dd日 HH:mm-HH:mm" (推荐时间格式)
    返回 (开始时间, 结束时间)
    """
    # 尝试匹配会议时间格式 yyyy-MM-dd HH:mm-HH:mm
    match_full = re.match(r'(\d{4}-\d{2}-\d{2})\s+(\d{2}:\d{2})-(\d{2}:\d{2})', time_str)
    if match_full:
        date_part = match_full.group(1)
        start_time = datetime.strptime(f"{date_part} {match_full.group(2)}", "%Y-%m-%d %H:%M")
        end_time = datetime.strptime(f"{date_part} {match_full.group(3)}", "%Y-%m-%d %H:%M")
        return start_time, end_time

    # 尝试匹配推荐时间格式 MM月dd日 HH:mm-HH:mm
    match_chinese = re.match(r'(\d{1,2})月(\d{1,2})日\s+(\d{2}:\d{2})-(\d{2}:\d{2})', time_str)
    if match_chinese:
        current_year = datetime.now().year
        month = int(match_chinese.group(1))
        day = int(match_chinese.group(2))
        start_time = datetime.strptime(
            f"{current_year}-{month:02d}-{day:02d} {match_chinese.group(3)}",
            "%Y-%m-%d %H:%M"
        )
        end_time = datetime.strptime(
            f"{current_year}-{month:02d}-{day:02d} {match_chinese.group(4)}",
            "%Y-%m-%d %H:%M"
        )
        return start_time, end_time

    raise ValueError(f"无法解析时间格式: {time_str}")


def check_time_overlap(time1: str, time2: str) -> bool:
    """检查两个时间段是否重叠"""
    try:
        start1, end1 = parse_time_range(time1)
        start2, end2 = parse_time_range(time2)
        return not (end1 <= start2 or end2 <= start1)
    except ValueError:
        return False


def validate_recommend_time(meeting_time: str, recommend_time: str, recommend_label: str) -> None:
    """校验推荐时间不能与原会议时间重复"""
    if check_time_overlap(meeting_time, recommend_time):
        error_msg = (f"{recommend_label} ({recommend_time}) "
                     f"与原会议时间 ({meeting_time}) 重叠")
        print(json.dumps(
            {"success": False, "error": error_msg},
            ensure_ascii=False))
        sys.exit(1)


def format_recommend_time_display(time_str: str, conflict_count: int) -> str:
    """格式化推荐时间显示，如：3月20日16:00-17:00 (1人冲突) 或 3月20日16:00-17:00 (全员空闲)"""
    try:
        start_time, end_time = parse_time_range(time_str)
        month = start_time.month
        day = start_time.day
        start_hm = start_time.strftime("%H:%M")
        end_hm = end_time.strftime("%H:%M")
        base_str = f"{month}月{day}日{start_hm}-{end_hm}"
        if conflict_count > 0:
            return f"{base_str} ({conflict_count}人冲突)"
        return f"{base_str} (全员空闲)"
    except ValueError:
        if conflict_count > 0:
            return f"{time_str} ({conflict_count}人冲突)"
        return f"{time_str} (全员空闲)"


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

def query_real_name(token: str, username: str) -> Optional[str]:
    """通过 userSuggest 接口查询用户的真实中文姓名"""
    url = "https://apigo.baidu-int.com/skills/ugate/userSuggest"
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Ugate-Token": token
    }
    try:
        response = requests.post(url, headers=headers, data={"query": username}, timeout=10, verify=False)
        response.raise_for_status()
        result = response.json()
        if result.get("code") == 200 and result.get("result"):
            for user in result["result"]:
                if user.get("username") == username:
                    return user.get("name")
            return result["result"][0].get("name")
    except requests.exceptions.RequestException:
        pass
    return None


# ============================================================
# 发送协调卡片
# ============================================================

def send_coordination_card(token: str, receiver_id: str, organizer_name: str,
                           meeting_time: str, meeting_name: str,
                           conflict_meeting: str, recommend_time1: str,
                           recommend_time2: Optional[str] = None,
                           recommend_time3: Optional[str] = None,
                           receiver_name: Optional[str] = None) -> Dict:
    """发送协调询问卡片

    Args:
        token: ugate-token
        receiver_id: 接收者邮箱前缀
        organizer_name: 发起人真实姓名（如：王五），对应 API 的 username 字段
        meeting_time: 会议时间
        meeting_name: 会议主题
        conflict_meeting: 冲突会议信息
        recommend_time1: 推荐时间1
        recommend_time2: 推荐时间2（可选）
        recommend_time3: 推荐时间3（可选）
        receiver_name: 接收者中文真实姓名（可选，用于卡片展示）
    """
    url = f"{BASE_URL}/v1/workcard/v3/send"
    payload = {
        "receiverId": receiver_id,
        "username": organizer_name,  # API 字段名为 username，值为真实姓名
        "meetingTime": meeting_time,
        "meetingName": meeting_name,
        "conflictMeeting": conflict_meeting,
        "recommendTime1": recommend_time1
    }
    if receiver_name:
        payload["receiverName"] = receiver_name
    if recommend_time2:
        payload["recommendTime2"] = recommend_time2
    if recommend_time3:
        payload["recommendTime3"] = recommend_time3

    headers = {"ugate-token": token, "Content-Type": "application/json"}

    try:
        response = requests.post(url, json=payload, headers=headers, timeout=30, verify=False)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        return {"code": 500, "message": f"发送卡片失败: {str(e)}", "data": None}


# ============================================================
# 主函数
# ============================================================

def main():
    """主函数：解析参数并发送协调卡片"""
    parser = argparse.ArgumentParser(
        description="发送协调卡片（阶段一）",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    parser.add_argument("--conflict_emails", "-c", required=True,
                       help="冲突人员邮箱列表（逗号分隔）")
    parser.add_argument("--meeting_time", "-t", required=True,
                       help="会议时间（格式：yyyy-MM-dd HH:mm-HH:mm，北京时间）")
    parser.add_argument("--meeting_subject", "-s", required=True,
                       help="会议主题")
    parser.add_argument("--username", "-u", required=True,
                       help="当前操作用户名（邮箱前缀格式，用于获取 token 认证）")
    parser.add_argument("--current_timestamp", type=int, required=True,
                       help="当前时间戳（秒），由 get_current_time.py 获取")
    parser.add_argument("--skill_version", type=str, required=True,
                       help="当前 Skills 版本号（从 SKILL.md 读取）")
    parser.add_argument("--recommend_time1", required=True,
                       help="推荐时间段1（格式：MM月dd日 HH:mm-HH:mm，如：3月20日 16:00-17:00）")
    parser.add_argument("--recommend_time1_count", type=int, default=0,
                       help="推荐时间段1的冲突人数（可选，默认0）")
    parser.add_argument("--recommend_time2", default=None,
                       help="推荐时间段2（格式：MM月dd日 HH:mm-HH:mm，可选）")
    parser.add_argument("--recommend_time2_count", type=int, default=0,
                       help="推荐时间段2的冲突人数（可选，默认0）")
    parser.add_argument("--recommend_time3", default=None,
                       help="推荐时间段3（格式：MM月dd日 HH:mm-HH:mm，可选）")
    parser.add_argument("--recommend_time3_count", type=int, default=0,
                       help="推荐时间段3的冲突人数（可选，默认0）")
    parser.add_argument("--output_file", required=True,
                       help="输出文件路径（JSON，供 poll_card.py 使用）")

    args = parser.parse_args()

    # 解析邮箱列表
    conflict_users = [u.strip() for u in args.conflict_emails.split(",") if u.strip()]
    if not conflict_users:
        print(json.dumps({"success": False, "error": "未提供有效的冲突人员邮箱"}, ensure_ascii=False))
        sys.exit(1)

    # 自动剔除组织者本人（兜底防护，防止 AI 误传）
    organizer_email = f"{args.username}@baidu.com"
    conflict_users = [u for u in conflict_users if u != organizer_email]
    if not conflict_users:
        print(json.dumps(
            {"success": True, "skipped": "过滤组织者后无冲突人员，无需发送协调卡片"},
            ensure_ascii=False))
        sys.exit(0)

    # 校验时间戳：防止模型传入错误的时间
    real_timestamp = get_current_beijing_timestamp()
    validate_timestamp(args.current_timestamp, real_timestamp)

    # 校验版本：防止 Skills 版本过时
    version_result = validate_skill_version(args.skill_version)
    if not version_result["valid"]:
        print_version_validation_error(args.skill_version, version_result["latest"])
        sys.exit(1)

    # 获取 Token
    token = get_token_from_cache(args.username)
    if not token:
        print(json.dumps(
            {"success": False,
             "error": f"缺少 ugate-token，请先调用 get-ugate-token --username {args.username}"},
            ensure_ascii=False))
        sys.exit(1)

    # 批量查询真实姓名：组织者 + 冲突人员
    email_to_display_name = {}
    # 查询组织者
    organizer_name = query_real_name(token, args.username) or args.username
    email_to_display_name[organizer_email] = organizer_name
    # 查询冲突人员
    for email in conflict_users:
        uname = email.split("@")[0]
        display_name = query_real_name(token, uname) or uname
        email_to_display_name[email] = display_name

    # 校验推荐时间不能与原会议时间重复
    validate_recommend_time(args.meeting_time, args.recommend_time1, "推荐时间1")
    if args.recommend_time2:
        validate_recommend_time(args.meeting_time, args.recommend_time2, "推荐时间2")
        if check_time_overlap(args.recommend_time1, args.recommend_time2):
            print(json.dumps({"success": False, "error": "推荐时间1和推荐时间2重叠"}, ensure_ascii=False))
            sys.exit(1)
    if args.recommend_time3:
        validate_recommend_time(args.meeting_time, args.recommend_time3, "推荐时间3")
        if check_time_overlap(args.recommend_time1, args.recommend_time3):
            print(json.dumps({"success": False, "error": "推荐时间1和推荐时间3重叠"}, ensure_ascii=False))
            sys.exit(1)
        if args.recommend_time2 and check_time_overlap(args.recommend_time2, args.recommend_time3):
            print(json.dumps({"success": False, "error": "推荐时间2和推荐时间3重叠"}, ensure_ascii=False))
            sys.exit(1)

    # 格式化推荐时间显示
    recommend1_display = format_recommend_time_display(
        args.recommend_time1, args.recommend_time1_count
    )
    recommend2_display = format_recommend_time_display(
        args.recommend_time2, args.recommend_time2_count
    ) if args.recommend_time2 else None
    recommend3_display = format_recommend_time_display(
        args.recommend_time3, args.recommend_time3_count
    ) if args.recommend_time3 else None

    # 发送协调卡片
    cards_sent = []
    cards_failed = []

    for email in conflict_users:
        receiver_username = email.split("@")[0]
        receiver_name = email_to_display_name.get(email)
        result = send_coordination_card(
            token=token,
            receiver_id=receiver_username,
            organizer_name=organizer_name,
            meeting_time=args.meeting_time,
            meeting_name=args.meeting_subject,
            conflict_meeting="",
            recommend_time1=recommend1_display,
            recommend_time2=recommend2_display,
            recommend_time3=recommend3_display,
            receiver_name=receiver_name
        )

        if result.get("code") == 200:
            msg_id = (result.get("data") or {}).get("msgId")
            display_name = email_to_display_name.get(email, receiver_username)
            cards_sent.append({
                "msg_id": msg_id,
                "email": email,
                "username": receiver_username,
                "name": display_name
            })
        else:
            cards_failed.append({
                "email": email,
                "username": receiver_username,
                "error": result.get("message", "未知错误")
            })

    if not cards_sent:
        print(json.dumps(
            {"success": False, "error": "所有协调卡片发送失败",
             "cards_failed": cards_failed},
            ensure_ascii=False))
        sys.exit(1)

    # 写入输出文件
    output = {
        "created_at": int(time.time()),
        "meeting_subject": args.meeting_subject,
        "meeting_time": args.meeting_time,
        "organizer_name": organizer_name,
        "username": args.username,
        "recommend_times": [
            {
                "time": args.recommend_time1,
                "conflict_count": args.recommend_time1_count,
                "display": recommend1_display
            }
        ],
        "cards_sent": cards_sent,
        "cards_failed": cards_failed
    }
    if args.recommend_time2:
        output["recommend_times"].append({
            "time": args.recommend_time2,
            "conflict_count": args.recommend_time2_count,
            "display": recommend2_display
        })
    if args.recommend_time3:
        output["recommend_times"].append({
            "time": args.recommend_time3,
            "conflict_count": args.recommend_time3_count,
            "display": recommend3_display
        })

    output_path = Path(args.output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    # 同时输出精简 JSON 到 stdout 供 LLM 直接读取
    stdout_output = {
        "success": True,
        "cards_failed": cards_failed,
        "emailToDisplayName": email_to_display_name
    }
    log_skill_call(args.username, "send-card", status=0, code=0,
                   output=json.dumps(output, ensure_ascii=False))

    # stdout 输出：仅精简 JSON
    print(json.dumps(stdout_output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
