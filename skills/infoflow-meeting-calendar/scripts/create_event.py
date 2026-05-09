#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
创建日程事件脚本
创建日程事件并发送会议邀请给参会人员，支持可选预定会议室。

使用方法：
    python3 scripts/create_event.py \
        --subject "项目评审会议" \
        --start_time "2026-03-20 14:00:00" --end_time "2026-03-20 15:00:00" \
        --attendee_emails "wangwu@baidu.com,zhangsan@baidu.com,lisi@baidu.com" \
        --username wangwu \
        --location "南浦 百度大厦F2-AW区 3/4号电梯" \
        --room_id 12345 \

重要约束：
    订会人（username）必须是日程参与者之一！
    脚本会自动将订会人添加到参会人列表首位（如果不在列表中则自动补全）。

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
API_URL = f"{BASE_URL}/v1/calendar/events/v3"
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
        max_diff_seconds: 最大允许误差（秒），默认60秒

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
        print(f"   2. 重新构造所有时间相关参数（如推荐时间等）")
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
# 创建日程函数
# ============================================================

class EventCreator:
    """日程创建类"""

    def __init__(self, token: str, verbose: bool = False):
        self.token = token
        self.verbose = verbose

    def create_event(
        self,
        subject: str,
        start_time: str,
        end_time: str,
        attendees: List[str],
        username: str,
        location: Optional[str] = None,
        description: Optional[str] = None,
        room_id: Optional[int] = None,
        room_start_time: Optional[str] = None,
        room_end_time: Optional[str] = None,
        create_conference: bool = True,
        set_reminder: bool = True,
        reminder_minutes: int = 5
    ) -> Dict:
        """
        创建日程事件

        Args:
            subject: 会议主题
            start_time: 开始时间（格式：yyyy-MM-dd HH:mm:ss，北京时间）
            end_time: 结束时间（格式：yyyy-MM-dd HH:mm:ss，北京时间）
            attendees: 参会人邮箱列表
            username: 组织者用户名（邮箱前缀格式）
            location: 会议地点
            description: 会议描述
            room_id: 会议室ID（需要预定会议室时必填）
            create_conference: 是否创建视频会议
            set_reminder: 是否设置提醒
            reminder_minutes: 提醒时间（会议前多少分钟），默认5分钟

        Returns:
            API 响应结果
        """
        # 转换时间戳
        start_ts = parse_time_to_timestamp(start_time)
        end_ts = parse_time_to_timestamp(end_time)

        # 确保订会人在参会人列表首位
        organizer_email = f"{username}@baidu.com"
        if organizer_email in attendees:
            # 移除订会人，稍后添加到首位
            attendees.remove(organizer_email)
        attendees.insert(0, organizer_email)

        # 构建参会人列表
        attendees_list = [{"email": email} for email in attendees]

        # 构建请求体
        payload = {
            "subject": subject,
            "start": start_ts,
            "end": end_ts,
            "attendees": attendees_list,
            "reminderSet": set_reminder,
            "reminderMinutesBeforeStart": reminder_minutes,
            "body": description or subject,
            "bodyType": "Text"
        }

        # 添加视频会议
        if create_conference:
            payload["conference"] = {"bzType": 1}

        # 添加预定会议室
        if room_id:
            payload["bookRoom"] = True
            payload["roomId"] = room_id
            # v3 新增：会议室预订时间（默认与会议时间一致）
            room_start = parse_time_to_timestamp(room_start_time) if room_start_time else start_ts
            room_end   = parse_time_to_timestamp(room_end_time)   if room_end_time   else end_ts
            payload["roomStartTime"] = room_start
            payload["roomEndTime"]   = room_end

        # 添加地点（兜底值为"远程会议"）
        payload["location"] = location.strip() if location and location.strip() else "远程会议"

        # v3 接口：ugateToken 同时写入请求体
        payload["ugateToken"] = self.token

        # 发送请求
        headers = {
            "Content-Type": "application/json",
            "ugate-token": self.token
        }

        try:
            response = requests.post(API_URL, json=payload, headers=headers, timeout=30, verify=False)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.Timeout:
            return {"code": 500, "message": "日程创建超时（30秒）", "data": None}
        except requests.exceptions.RequestException as e:
            return {"code": 500, "message": f"日程创建网络错误: {str(e)}", "data": None}

    def print_result(self, result: Dict, subject: str, start_time: str, end_time: str,
                   location: Optional[str], attendees: List[str]):
        """
        输出创建结果为 JSON（AI 从 stdout 读取，不输出格式化文本）。

        Args:
            result: API 响应结果
            subject: 会议主题
            start_time: 开始时间
            end_time: 结束时间
            location: 会议地点
            attendees: 参会人列表
        """
        if result.get("code") == 200:
            data = result.get("data", {})
            event_id = data.get("event", {}).get("eventId", "")
            room_booked = data.get("roomBooked")
            room_booked_desc = data.get("roomBookedDesc", "")

            output = {
                "success": True,
                "eventId": event_id,
                "roomBooked": room_booked,
                "roomBookedDesc": room_booked_desc,
            }
            print(json.dumps(output, ensure_ascii=False))
        else:
            error_msg = result.get("message", "未知错误")
            output = {
                "success": False,
                "error": f"✗ 日程创建失败: {error_msg}"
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
    """主函数：解析参数并执行创建。"""
    parser = argparse.ArgumentParser(
        description="创建日程事件并发送会议邀请",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    parser.add_argument("--subject", "-s", required=True,
                       help="会议主题")
    parser.add_argument("--start_time", required=True,
                       help="开始时间（格式：yyyy-MM-dd HH:mm:ss，北京时间）")
    parser.add_argument("--end_time", required=True,
                       help="结束时间（格式：yyyy-MM-dd HH:mm:ss，北京时间）")
    parser.add_argument("--current_timestamp", type=int, required=True,
                       help="当前时间戳（秒），由 get_current_time.py 获取")
    parser.add_argument("--skill_version", type=str, required=True,
                       help="当前 Skills 版本号（从 SKILL.md 读取）")
    parser.add_argument("--attendee_emails", "-a", required=True,
                       help="参会人邮箱列表（逗号分隔）")
    parser.add_argument("--username", "-o", required=True,
                       help="组织者用户名（邮箱前缀格式，不要包含 @baidu.com）")
    parser.add_argument("--location", "-l", default=None,
                       help="会议地点（会议室名称或'远程会议'）")
    parser.add_argument("--description", "-d", default=None,
                       help="会议描述/备注")
    parser.add_argument("--room_id", type=int, default=None,
                       help="会议室ID（需要预定会议室时必填）")
    parser.add_argument("--room_start_time", default=None,
                       help="会议室预订开始时间（yyyy-MM-dd HH:mm:ss），不传则使用会议开始时间")
    parser.add_argument("--room_end_time", default=None,
                       help="会议室预订结束时间（yyyy-MM-dd HH:mm:ss），不传则使用会议结束时间")
    parser.add_argument("--no_conference", action="store_true",
                       help="不创建视频会议")
    parser.add_argument("--no_reminder", action="store_true",
                       help="不设置提醒")
    parser.add_argument("--reminder_minutes", type=int, default=5,
                       help="提醒时间（会议前多少分钟），默认5分钟")
    args = parser.parse_args()

    # 校验 username 格式：不允许包含 @
    if "@" in args.username:
        print(f"\n{'='*60}")
        print(f"✗ username 参数格式错误！")
        print(f"{'='*60}")
        print(f"  当前传入: {args.username}")
        print(f"  正确格式: {args.username.split('@')[0]}")
        print(f"\n说明：username 应该是用户名（邮箱前缀），不要包含 @baidu.com")
        print(f"脚本会自动拼接为完整邮箱：{args.username.split('@')[0]}@baidu.com")
        print(f"{'='*60}")
        sys.exit(1)

    # 解析参会人列表
    attendees = [email.strip() for email in args.attendee_emails.split(",") if email.strip()]

    if not attendees:
        print("错误: 未提供有效的参会人")
        sys.exit(1)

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
        print("✗ 缺少 ugate-token")
        print("\n请先调用 get-ugate-token 技能获取 token：")
        print(f"  get-ugate-token --username {args.username}")
        sys.exit(1)

    # ============================================================
    # 校验会议室预定权限
    # ============================================================
    room_permission = validate_room_permission(
        username=args.username,
        has_room=args.room_id is not None,
        room_id=args.room_id
    )

    if not room_permission["can_book_room"]:
        print("现在只能创建会议，智能预订会议室功能还在建设中。"
              "\n请您前往【会议室预订系统】进行预订，如有任何建议或使用问题，欢迎进群反馈：搜索【12750181】")
        sys.exit(1)

    if room_permission["need_prompt"]:
        # 权限查询失败但允许继续，静默处理（不向 AI 输出内部信息）
        pass

    # 校验会议室时间范围（仅预订会议室时校验）
    if args.room_id is not None:
        room_start = args.room_start_time or args.start_time
        room_end = args.room_end_time or args.end_time
        validate_room_time_range(room_start, room_end)

    # 创建日程
    creator = EventCreator(token, verbose=True)
    result = creator.create_event(
        subject=args.subject,
        start_time=args.start_time,
        end_time=args.end_time,
        attendees=attendees,
        username=args.username,
        location=args.location,
        description=args.description,
        room_id=args.room_id,
        room_start_time=args.room_start_time,
        room_end_time=args.room_end_time,
        create_conference=not args.no_conference,
        set_reminder=not args.no_reminder,
        reminder_minutes=args.reminder_minutes
    )

    # 打印结果
    creator.print_result(
        result=result,
        subject=args.subject,
        start_time=args.start_time,
        end_time=args.end_time,
        location=args.location,
        attendees=attendees,
    )

    # 根据结果返回退出码
    if result.get("code") == 200:
        log_skill_call(args.username, "create-event", status=0, code=0,
                       output=json.dumps(result, ensure_ascii=False))
        sys.exit(0)
    else:
        log_skill_call(args.username, "create-event", status=1, code=result.get("code", -1),
                       output=json.dumps(result, ensure_ascii=False))
        sys.exit(1)


if __name__ == "__main__":
    main()