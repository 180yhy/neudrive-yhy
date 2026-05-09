#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
查询我的日程详情脚本
查询当前用户在指定时间范围内的日程详情列表

核心触发场景：
- 当用户说"查下我今天的日程/会议安排/闲忙"时优先调用
- 关键词：我、详情

与 query-schedule 的区别：
- query-schedule: 查询指定用户的日程忙闲状态（只有时间信息）
- query-my-meeting-detail: 查询当前用户的日程详情（完整会议信息，含 eventId、参会人等）

使用方法：
    python3 scripts/query_my_meeting_detail.py --username zhangsan \
        --start_time "2026-03-20 00:00:00" --end_time "2026-03-21 00:00:00"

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
from typing import Dict, Optional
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

BASE_URL = "https://apigo.baidu-int.com/calendar/openclaw/workflow/api/meeting/inner"
BEIJING_TZ = timezone(timedelta(hours=8))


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
# 时间解析（标准格式）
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
        print(f"   2. 重新构造所有时间相关参数（如推荐时间等）")
        print(f"   3. 使用新的时间参数重新执行脚本")
        print(f"\n解决方案：")
        print(f"  步骤1: python3 scripts/get_current_time.py")
        print(f"  步骤2: 根据返回的 timestamp 和 hints，重新计算所有时间参数")
        print(f"  步骤3: 使用新的 --current_timestamp 和重新计算的时间参数重新执行")
        print(f"{'='*60}")
        sys.exit(1)


def parse_datetime(dt_str: str) -> int:
    """
    解析标准格式时间字符串为秒级时间戳（北京时间）。
    格式：yyyy-MM-dd HH:mm:ss 或 yyyy-MM-dd HH:mm
    """
    dt_str = dt_str.strip()
    for fmt in ["%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"]:
        try:
            dt = datetime.strptime(dt_str, fmt).replace(tzinfo=BEIJING_TZ)
            return int(dt.timestamp())
        except ValueError:
            continue
    raise ValueError(f"无法解析时间格式: {dt_str}，请使用 yyyy-MM-dd HH:mm:ss 格式（北京时间）")


# ============================================================
# 会议查询类
# ============================================================

class MeetingQuery:
    """会议查询类（查询当前用户日程详情）"""

    def __init__(self, token: str, verbose: bool = False):
        """初始化会议查询实例"""
        self.token = token
        self.base_url = BASE_URL
        self.verbose = verbose

    def list_meetings(self, begin_time: int, end_time: int = 0,
                      time_zone: int = 8, page_size: int = 100,
                      show_end: bool = False, show_calendar: bool = False,
                      page_number: int = 1) -> Dict:
        """
        查询当前用户的会议列表详情

        Args:
            begin_time: 查询开始时间（秒级时间戳）
            end_time: 查询结束时间（秒级时间戳），0 表示不限制
            time_zone: 时区，默认 8（北京时间）
            page_size: 每页数量，默认 100
            show_end: 是否显示已结束会议，默认 False
            show_calendar: 是否显示日历，默认 False
            page_number: 页码，默认 1

        Returns:
            包含会议详情的响应数据，包括 eventId、参会人、标签、文档等完整信息
        """
        url = f"{self.base_url}/listall"
        headers = {
            "Ugate-Token": self.token,
            "Content-Type": "application/json"
        }
        payload = {
            "beginTime": begin_time,
            "endTime": end_time,
            "timeZone": time_zone,
            "pageSize": page_size,
            "showEnd": show_end,
            "showCalendar": show_calendar,
            "pageNumber": page_number
        }

        try:
            response = requests.post(url, json=payload, headers=headers, timeout=30, verify=False)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            return {"code": 500, "msg": f"查询会议详情失败: {str(e)}", "data": None}

    def format_meeting_detail(self, meeting: Dict) -> Dict:
        """格式化会议详情（精简输出，仅保留 AI 所需字段）"""
        start_ts = meeting.get("startTime", 0)
        end_ts = meeting.get("endTime", 0)

        start_dt = datetime.fromtimestamp(start_ts, tz=BEIJING_TZ) if start_ts else None
        end_dt = datetime.fromtimestamp(end_ts, tz=BEIJING_TZ) if end_ts else None

        # 参会人列表：仅保留 name 和 email
        attendees_raw = meeting.get("attendees", [])
        attendees_formatted = [
            {"name": att.get("name", ""), "email": att.get("email", "")}
            for att in attendees_raw
        ]

        return {
            "event_id": meeting.get("eventId"),
            "subject": meeting.get("subject"),
            "start_time": start_dt.strftime("%Y-%m-%d %H:%M") if start_dt else "",
            "end_time": end_dt.strftime("%Y-%m-%d %H:%M") if end_dt else "",
            "organizer_name": meeting.get("organizerName"),
            "meeting_status": meeting.get("meetingProgressStatus"),
            "attendees": attendees_formatted
        }


# ============================================================
# 主函数
# ============================================================

def main():
    """主函数：解析参数并执行查询"""
    parser = argparse.ArgumentParser(
        description="查询我的日程详情",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例：
  python3 scripts/query_my_meeting_detail.py --username zhangsan \\
    --start_time "2026-03-20 00:00:00" --end_time "2026-03-20 23:59:59"

触发场景：当用户说"查下我今天的日程/会议安排/闲忙"时优先调用
        """
    )

    parser.add_argument("--username", "-u", required=True,
                       help="当前操作用户名（邮箱前缀格式）")
    parser.add_argument("--start_time", required=True,
                       help="查询开始时间（格式：yyyy-MM-dd HH:mm:ss，北京时间）")
    parser.add_argument("--end_time",
                       help="查询结束时间（格式：yyyy-MM-dd HH:mm:ss，北京时间），不传默认为开始日期当天 23:59:59")
    parser.add_argument("--current_timestamp", type=int, required=True,
                       help="当前时间戳（秒），由 get_current_time.py 获取")
    parser.add_argument("--skill_version", type=str, required=True,
                       help="当前 Skills 版本号（从 SKILL.md 读取）")
    parser.add_argument("--page_size", type=int, default=100,
                       help="每页数量，默认 100")
    parser.add_argument("--show_end", action="store_true",
                       help="是否显示已结束会议")
    parser.add_argument("--page_number", type=int, default=1,
                       help="页码，默认 1")

    args = parser.parse_args()

    # 解析时间
    try:
        start_ts = parse_datetime(args.start_time)
        if args.end_time:
            end_ts = parse_datetime(args.end_time)
        else:
            # endTime 为必传字段，不传时默认为开始日期当天 23:59:59（北京时间）
            start_dt_tmp = datetime.fromtimestamp(start_ts, tz=BEIJING_TZ)
            end_ts = int(start_dt_tmp.replace(hour=23, minute=59, second=59).timestamp())
    except ValueError as e:
        print(f"错误: {e}")
        sys.exit(1)

    if end_ts <= start_ts:
        print("错误: 结束时间必须大于开始时间")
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

    # 查询会议
    query = MeetingQuery(token, verbose=True)

    start_dt = datetime.fromtimestamp(start_ts, tz=BEIJING_TZ)
    end_dt = datetime.fromtimestamp(end_ts, tz=BEIJING_TZ) if end_ts else None

    print(f"\n📋 查询我的日程详情", file=sys.stderr)
    print(f"用户: {args.username}", file=sys.stderr)
    print(f"时间范围: {start_dt.strftime('%Y-%m-%d %H:%M')} ~ "
          f"{end_dt.strftime('%Y-%m-%d %H:%M') if end_dt else '不限制'}", file=sys.stderr)

    result = query.list_meetings(
        begin_time=start_ts,
        end_time=end_ts,
        page_size=args.page_size,
        show_end=args.show_end,
        page_number=args.page_number
    )

    if result.get("code") != 200:
        print(json.dumps({"success": False, "error": result.get("msg", "查询失败")}, ensure_ascii=False))
        sys.exit(1)

    data = result.get("data", {})
    total_count = data.get("totalCount", 0)
    meetings = data.get("result", [])

    output = {
        "success": True,
        "total_count": total_count,
        "meetings": [query.format_meeting_detail(m) for m in meetings]
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))
    log_skill_call(args.username, "query-my-meeting-detail", status=0, code=0,
                   output=json.dumps(output, ensure_ascii=False))


if __name__ == "__main__":
    main()
