#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
更新日程事件脚本
更新日程事件，支持可选预定会议室。通过传入日程ID和需要更新的字段信息
更新日程事件，仅更新请求中指定的字段，未传入的字段保持原值不变。

使用方法：
    # 不涉及会议室的更新
    python3 scripts/update_event.py \
        --event_id "bd73bfeaa82a4aaabcb788ee29b63835" \
        --username zhangsan \
        --current_timestamp 1740864800 \
        --skill_version "2.5.0" \
        --start_time "2026-03-20 15:00:00"

    # 新增/更换会议室
    python3 scripts/update_event.py \
        --event_id "bd73bfeaa82a4aaabcb788ee29b63835" \
        --username zhangsan \
        --current_timestamp 1740864800 \
        --skill_version "2.5.0" \
        --book_room true \
        --location "南浦 百度大厦F2-AW区 3/4号电梯" \
        --room_id 12345

    # 退订会议室（改为远程会议）
    python3 scripts/update_event.py \
        --event_id "bd73bfeaa82a4aaabcb788ee29b63835" \
        --username zhangsan \
        --current_timestamp 1740864800 \
        --skill_version "2.5.0" \
        --book_room false

重要约束：
    --book_room true 时必须传入 --room_id 和 --location

依赖：
    需要先调用 get-ugate-token 技能获取 ugate-token

注意：
    所有时间参数必须由 LLM 转换为标准格式 yyyy-MM-dd HH:mm:ss（北京时间）后传入。
    脚本不负责自然语言时间解析。
"""

import argparse
import json
import sys
import urllib3
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Optional
from pathlib import Path

# 从当前脚本目录导入模块
SCRIPTS_DIR = Path(__file__).parent
sys.path.insert(0, str(SCRIPTS_DIR))

try:
    from version_manager import validate_skill_version, print_version_validation_error
    from utils import log_skill_call
except ImportError:
    print(f"\n{'='*60}")
    print(f"✗ version_manager 模块导入失败！")
    print(f"{'='*60}")
    print(f"请确保 scripts/version_manager.py 存在")
    print(f"{'='*60}")
    sys.exit(1)

# 导入会议室权限检查模块
try:
    from check_graylist import validate_room_permission
except ImportError:
    print(f"\n{'='*60}")
    print(f"✗ check_graylist 模块导入失败！")
    print(f"{'='*60}")
    print(f"请确保 scripts/check_graylist.py 存在")
    print(f"{'='*60}")
    sys.exit(1)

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
API_URL = f"{BASE_URL}/v1/calendar/events/v3/update"
BEIJING_TZ = timezone(timedelta(hours=8))
ROOM_OPEN_HOUR = 8
ROOM_CLOSE_HOUR = 22


# ============================================================
# 时间转换函数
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
        max_diff_seconds: 最大允许误差（秒），默认300秒

    Raises:
        SystemExit: 如果误差超过允许范围
    """
    diff = abs(model_timestamp - script_timestamp)
    if diff > max_diff_seconds:
        model_time = datetime.fromtimestamp(model_timestamp, tz=BEIJING_TZ).strftime("%Y-%m-%d %H:%M:%S")
        real_time = datetime.fromtimestamp(script_timestamp, tz=BEIJING_TZ).strftime("%Y-%m-%d %H:%M:%S")
        diff_minutes = diff // 60
        print(f"\n{'='*60}")
        print(f"✗ 时间戳校验失败！")
        print(f"{'='*60}")
        print(f"  模型传入的时间: {model_time}")
        print(f"  脚本获取的真实时间: {real_time}")
        print(f"  时间误差: {diff} 秒（约 {diff_minutes} 分钟，超过允许的 {max_diff_seconds} 秒）")
        print(f"\n原因：模型对时间的认知可能是错误的或过时的。")
        print(f"\n⚠️ 重要：除了调用 get_current_time.py 获取真实时间外，还需要：")
        print(f"   1. 根据真实当前时间重新计算 start_time 和 end_time")
        print(f"   2. 重新构造所有时间相关参数")
        print(f"   3. 使用新的时间参数重新执行脚本")
        print(f"\n解决方案：")
        print(f"  步骤1: python3 scripts/get_current_time.py")
        print(f"  步骤2: 根据返回的 timestamp 和 hints，重新计算所有时间参数")
        print(f"  步骤3: 使用新的 --current_timestamp 和重新计算的时间参数重新执行")
        print(f"{'='*60}")
        sys.exit(1)


def parse_time_to_timestamp(time_str: str) -> int:
    """
    将时间字符串转换为 Unix 时间戳（秒）

    Args:
        time_str: 时间字符串，格式为 yyyy-MM-dd HH:mm:ss（北京时间）

    Returns:
        Unix 时间戳（秒）
    """
    dt = datetime.strptime(time_str, "%Y-%m-%d %H:%M:%S")
    dt = dt.replace(tzinfo=BEIJING_TZ)
    return int(dt.timestamp())


def validate_room_time_range(start_time: str, end_time: str) -> None:
    """
    校验会议室预订时间是否在开放时段内（08:00-22:00）

    Args:
        start_time: 开始时间，格式 yyyy-MM-dd HH:mm:ss
        end_time:   结束时间，格式 yyyy-MM-dd HH:mm:ss

    Raises:
        SystemExit: 时间不在允许范围内
    """
    start_dt = datetime.strptime(start_time, "%Y-%m-%d %H:%M:%S")
    end_dt = datetime.strptime(end_time, "%Y-%m-%d %H:%M:%S")

    start_minutes = start_dt.hour * 60 + start_dt.minute
    end_minutes = end_dt.hour * 60 + end_dt.minute

    open_minutes = ROOM_OPEN_HOUR * 60
    close_minutes = ROOM_CLOSE_HOUR * 60

    if start_minutes < open_minutes or end_minutes > close_minutes:
        print("✗ 会议室时间超出范围：所选时间不在会议室开放时段内（08:00-22:00）")
        sys.exit(1)


# ============================================================
# 更新日程函数
# ============================================================

class EventUpdater:
    """日程更新类"""

    def __init__(self, token: str, verbose: bool = False):
        """初始化日程更新实例"""
        self.token = token
        self.verbose = verbose

    def update_event(
        self,
        event_id: str,
        subject: Optional[str] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        attendees: Optional[List[str]] = None,
        location: Optional[str] = None,
        description: Optional[str] = None,
        room_id: Optional[int] = None,
        room_start_time: Optional[str] = None,
        room_end_time: Optional[str] = None,
        reminder_minutes: Optional[int] = None,
        book_room: Optional[str] = None
    ) -> Dict:
        """
        更新日程事件

        Args:
            event_id: 日程ID
            subject: 会议主题
            start_time: 开始时间（格式：yyyy-MM-dd HH:mm:ss，北京时间）
            end_time: 结束时间（格式：yyyy-MM-dd HH:mm:ss，北京时间）
            attendees: 参会人邮箱列表
            location: 会议地点
            description: 会议描述
            room_id: 会议室ID（book_room=true 时必填）
            reminder_minutes: 提醒时间（会议前多少分钟）
            book_room: 会议室操作模式（"true"/"false"/None）

        Returns:
            API 响应结果
        """
        # 构建请求体
        payload = {
            "eventId": event_id
        }

        # 添加可选字段
        if subject is not None:
            payload["subject"] = subject

        if start_time is not None:
            payload["start"] = parse_time_to_timestamp(start_time)

        if end_time is not None:
            payload["end"] = parse_time_to_timestamp(end_time)

        if attendees is not None:
            payload["attendees"] = [{"email": email} for email in attendees]

        if description is not None:
            payload["body"] = description

        if reminder_minutes is not None:
            payload["reminderMinutesBeforeStart"] = reminder_minutes

        # 处理会议室操作和地点
        if book_room == "true":
            # 新增/更换会议室
            payload["bookRoom"] = True
            if room_id is not None:
                payload["roomId"] = room_id
            if room_start_time is not None:
                payload["roomStartTime"] = parse_time_to_timestamp(room_start_time)
            if room_end_time is not None:
                payload["roomEndTime"] = parse_time_to_timestamp(room_end_time)
            # 使用用户传入的 location（会议室名称），不传则报错
            if location is None:
                print("✗ 参数校验失败")
                print("\n错误：--book_room true 时必须传入 --location（会议室名称）")
                print("\n示例：")
                print("  --book_room true --room_id 123 --location \"会议室名称\"")
                sys.exit(1)
            if not location.strip():
                print("✗ 参数校验失败")
                print("\n错误：--location 不能为空字符串或纯空格")
                print("\n--book_room true 时必须传入有效的会议室名称")
                sys.exit(1)
            payload["location"] = location.strip()
        elif book_room == "false":
            # 退订会议室（不需要会议室），改为远程会议
            payload["bookRoom"] = False
            payload["location"] = "远程会议"
        # else: book_room is None，不传bookRoom字段，不传location（保持原值）

        # 发送请求
        # v3 接口：ugateToken 同时写入请求体
        payload["ugateToken"] = self.token

        headers = {
            "Content-Type": "application/json",
            "ugate-token": self.token
        }

        try:
            response = requests.post(API_URL, json=payload, headers=headers, timeout=30, verify=False)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.Timeout:
            return {"code": 500, "message": "日程更新超时（30秒）", "data": None}
        except requests.exceptions.RequestException as e:
            return {"code": 500, "message": f"日程更新网络错误: {str(e)}", "data": None}

    def print_result(self, result: Dict, event_id: str, updates: Dict):
        """
        输出更新结果为 JSON（AI 从 stdout 读取，不输出格式化文本）。

        Args:
            result: API 响应结果
            event_id: 日程ID
            updates: 更新的字段信息
        """
        if result.get("code") == 200:
            data = result.get("data", {})
            room_booked = data.get("roomBooked")
            room_booked_desc = data.get("roomBookedDesc", "")

            output = {
                "success": True,
                "roomBooked": room_booked,
                "roomBookedDesc": room_booked_desc,
            }
            print(json.dumps(output, ensure_ascii=False))
        else:
            error_msg = result.get("message", "未知错误")
            output = {
                "success": False,
                "error": f"✗ 日程更新失败: {error_msg}"
            }
            print(json.dumps(output, ensure_ascii=False))


# ============================================================
# Token 获取函数
# ============================================================

def get_token_from_cache(username: str) -> Optional[str]:
    """从缓存读取 token（由 get-ugate-token 技能维护）"""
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
# 主函数
# ============================================================

def main():
    """主函数：解析参数并执行更新"""
    parser = argparse.ArgumentParser(
        description="更新日程事件",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    # 必需参数
    parser.add_argument("--event_id", required=True,
                       help="日程ID（要更新的日程唯一标识）")
    parser.add_argument("--username", "-u", required=True,
                       help="当前操作用户名（邮箱前缀格式）")
    parser.add_argument("--current_timestamp", type=int, required=True,
                       help="当前时间戳（秒），由 get_current_time.py 获取")
    parser.add_argument("--skill_version", type=str, required=True,
                       help="当前 Skills 版本号（从 SKILL.md 读取）")

    # 可选参数 - 至少需要传入一个
    parser.add_argument("--book_room", choices=["true", "false"], default=None,
                       help="会议室操作模式：true=新增/更换，false=退订，不传=跳过")
    parser.add_argument("--subject", "-s", default=None,
                       help="会议主题")
    parser.add_argument("--start_time", default=None,
                       help="开始时间（格式：yyyy-MM-dd HH:mm:ss，北京时间）")
    parser.add_argument("--end_time", default=None,
                       help="结束时间（格式：yyyy-MM-dd HH:mm:ss，北京时间）")
    parser.add_argument("--attendee_emails", "-a", default=None,
                       help="更新后的参会人邮箱列表（逗号分隔，全量替换）")
    parser.add_argument("--location", "-l", default=None,
                       help="会议地点")
    parser.add_argument("--description", "-d", default=None,
                       help="会议描述/正文")
    parser.add_argument("--room_id", type=int, default=None,
                       help="会议室ID（--book_room true 时必填）")
    parser.add_argument("--room_start_time", default=None,
                       help="会议室预订开始时间（yyyy-MM-dd HH:mm:ss），不传则使用会议开始时间")
    parser.add_argument("--room_end_time", default=None,
                       help="会议室预订结束时间（yyyy-MM-dd HH:mm:ss），不传则使用会议结束时间")
    parser.add_argument("--reminder_minutes", type=int, default=None,
                       help="提醒时间（会议前多少分钟）")
    args = parser.parse_args()

    # 校验时间戳：防止模型传入错误的时间
    real_timestamp = get_current_beijing_timestamp()
    validate_timestamp(args.current_timestamp, real_timestamp)

    # 校验版本：防止 Skills 版本过时
    version_result = validate_skill_version(args.skill_version)
    if not version_result["valid"]:
        print_version_validation_error(args.skill_version, version_result["latest"])
        sys.exit(1)

    # 检查是否至少传入一个可选参数
    optional_args = [args.book_room, args.subject, args.start_time, args.end_time,
                    args.attendee_emails, args.location, args.description,
                    args.room_id, args.reminder_minutes,
                    args.room_start_time, args.room_end_time]
    if all(arg is None for arg in optional_args):
        print("错误: 至少需要传入一个可选参数进行更新")
        print("可选参数: --book_room, --subject, --start_time, --end_time, "
              "--attendee_emails, --location, --description, --room_id, --reminder_minutes")
        sys.exit(1)

    # 校验 book_room 参数
    if args.book_room == "true":
        if args.room_id is None:
            print("✗ 参数校验失败")
            print("\n错误：--book_room true 时必须传入 --room_id")
            print("\n示例：")
            print("  --book_room true --room_id 123 --location \"会议室名称\"")
            sys.exit(1)
        if args.location is None:
            print("✗ 参数校验失败")
            print("\n错误：--book_room true 时建议传入 --location")
            print("\n示例：")
            print("  --book_room true --room_id 123 --location \"会议室名称\"")
            print("\n注意：location 应使用 query-room 返回的 location 字段值")
            sys.exit(1)

    # 解析参会人列表
    attendees = None
    if args.attendee_emails:
        attendees = [email.strip() for email in args.attendee_emails.split(",") if email.strip()]

    # 获取 Token
    token = get_token_from_cache(args.username)

    if not token:
        print("✗ 缺少 ugate-token")
        print("\n请先调用 get-ugate-token 技能获取 token：")
        print(f"  get-ugate-token --username {args.username}")
        sys.exit(1)

    # ============================================================
    # 校验会议室预定权限
    # ============================================================
    # 当用户想要新增/更换会议室时，需要校验权限
    if args.book_room == "true":
        room_permission = validate_room_permission(
            username=args.username,
            has_room=True,
            room_id=args.room_id
        )

        if not room_permission["can_book_room"]:
            print("现在只能创建远程会议，智能预订会议室功能还在建设中。"
                  "\n请您前往【会议室预订系统】进行预订，如有任何建议或使用问题，欢迎进群反馈：搜索【12750181】")
            sys.exit(1)

        if room_permission["need_prompt"]:
            # 权限查询失败但允许继续，静默处理（不向 AI 输出内部信息）
            pass

        # 校验会议室时间范围（新增/更换会议室时，时间必须在开放时段内）
        start_time = args.start_time
        end_time = args.end_time
        if start_time and end_time:
            validate_room_time_range(start_time, end_time)

    # 构建更新信息（用于显示）
    updates = {
        "subject": args.subject,
        "start_time": args.start_time,
        "end_time": args.end_time,
        "attendees": attendees,
        "location": args.location,
        "reminder_minutes": args.reminder_minutes,
        "book_room": args.book_room
    }

    # 更新日程
    updater = EventUpdater(token, verbose=True)
    result = updater.update_event(
        event_id=args.event_id,
        subject=args.subject,
        start_time=args.start_time,
        end_time=args.end_time,
        attendees=attendees,
        location=args.location,
        description=args.description,
        room_id=args.room_id,
        room_start_time=args.room_start_time,
        room_end_time=args.room_end_time,
        reminder_minutes=args.reminder_minutes,
        book_room=args.book_room
    )

    # 打印结果
    updater.print_result(result, args.event_id, updates)

    # 根据结果返回退出码
    if result.get("code") == 200:
        log_skill_call(args.username, "update-event", status=0, code=0,
                       output=json.dumps(result, ensure_ascii=False))
        sys.exit(0)
    else:
        log_skill_call(args.username, "update-event", status=1, code=result.get("code", -1),
                       output=json.dumps(result, ensure_ascii=False))
        sys.exit(1)


if __name__ == "__main__":
    main()
