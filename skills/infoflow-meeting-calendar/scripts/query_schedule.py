#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
查询日程忙闲脚本
查询指定用户在指定日期的日程忙闲状态

使用方法：
    python3 scripts/query_schedule.py --attendee_emails "zhangsan@baidu.com" \
        --start_time "2026-03-20 10:00:00" --end_time "2026-03-20 22:00:00" \
        --username zhangsan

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
    print(json.dumps(
        {"success": False, "error": "version_manager 模块导入失败，请确保 scripts/version_manager.py 存在"},
        ensure_ascii=False))
    sys.exit(1)

# 禁用 SSL 警告（内网环境证书验证问题）
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

try:
    import requests
except ImportError:
    print(json.dumps(
        {"success": False, "error": "requests module is required. Install with: pip install requests"},
        ensure_ascii=False))
    sys.exit(1)


# ============================================================
# 常量配置
# ============================================================

BASE_URL = "https://apigo.baidu-int.com/meeting-agent/ai-meeting/openClaw"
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


def build_name_map(token: str, emails: List[str]) -> Dict[str, str]:
    """批量查询邮箱对应的中文真实姓名，返回 email → name 映射

    Args:
        token: ugate-token
        emails: 邮箱列表

    Returns:
        dict: {email: 中文姓名}，查不到的不包含在内
    """
    url = "https://apigo.baidu-int.com/skills/ugate/userSuggest"
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Ugate-Token": token
    }
    name_map = {}
    for email in emails:
        username = email.split("@")[0]
        try:
            response = requests.post(url, headers=headers, data={"query": username}, timeout=10, verify=False)
            response.raise_for_status()
            result = response.json()
            if result.get("code") == 200 and result.get("result"):
                for user in result["result"]:
                    if user.get("username") == username:
                        name_map[email] = user.get("name", username)
                        break
                else:
                    name_map[email] = result["result"][0].get("name", username)
        except requests.exceptions.RequestException:
            pass
    return name_map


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
# 日程查询类
# ============================================================

class ScheduleQuery:
    """日程查询类"""

    def __init__(self, token: str, verbose: bool = False):
        """初始化日程查询实例"""
        self.token = token
        self.base_url = BASE_URL
        self.verbose = verbose

    def query_freebusy(self, emails: List[str], start_time: int, end_time: int) -> Dict:
        """
        查询用户忙闲状态

        Args:
            start_time: 开始时间戳（秒）
            end_time: 结束时间戳（秒）

        注意: /v1/calendar/* 系列接口直接接收秒级时间戳，无需转换
        """
        url = f"{self.base_url}/v1/calendar/freebusy"
        headers = {
            "ugate-token": self.token,
            "Content-Type": "application/json"
        }
        # ✅ /v1/calendar/* 接口使用秒级时间戳，与内部统一
        payload = {
            "startTime": start_time,
            "endTime": end_time,
            "emails": emails
        }

        try:
            response = requests.post(url, json=payload, headers=headers, timeout=30, verify=False)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            return {"code": 500, "message": f"查询忙闲状态失败: {str(e)}", "data": None}

    def analyze_free_slots(self, freebusy_data: Dict, start_ts: int, end_ts: int,
                          slot_duration: int = 60, name_map: Optional[Dict[str, str]] = None) -> List[Dict]:
        """分析空闲时间段"""
        if name_map is None:
            name_map = {}
        if freebusy_data.get("code") != 200:
            return []

        users = (freebusy_data.get("data") or {}).get("users", [])
        if not users:
            return []

        # 收集所有忙碌时间段
        busy_periods = []
        for user in users:
            for apt in user.get("appointments", []):
                busy_periods.append({
                    "start": apt.get("start_time"),
                    "end": apt.get("end_time"),
                    "subject": apt.get("subject", ""),
                    "user": user.get("email")
                })

        # 生成时段列表
        slots = []
        current_ts = start_ts

        while current_ts < end_ts:
            slot_start = current_ts
            slot_end = current_ts + slot_duration * 60

            if slot_end > end_ts:
                break

            # 检查该时段的冲突情况
            busy_users = set()
            for period in busy_periods:
                if not (period["end"] <= slot_start or period["start"] >= slot_end):
                    busy_users.add(period["user"])

            start_dt = datetime.fromtimestamp(slot_start, tz=BEIJING_TZ)
            end_dt = datetime.fromtimestamp(slot_end, tz=BEIJING_TZ)

            slot = {
                "start_time": start_dt.strftime("%H:%M"),
                "end_time": end_dt.strftime("%H:%M"),
                "is_all_free": len(busy_users) == 0
            }
            if busy_users:
                slot["busy_users"] = list(busy_users)
                slot["busy_user_names"] = [name_map.get(e, e.split("@")[0]) for e in busy_users]
            slots.append(slot)

            current_ts += slot_duration * 60

        # 合并相邻且 busy_users 相同的时段
        merged = []
        for slot in slots:
            if merged and merged[-1]["end_time"] == slot["start_time"] \
                    and set(merged[-1].get("busy_users", [])) == set(slot.get("busy_users", [])):
                merged[-1]["end_time"] = slot["end_time"]
            else:
                merged.append(slot)

        # 按忙碌人数排序（少到多），同忙碌人数按时间排序
        merged.sort(key=lambda x: (len(x.get("busy_users", [])), x["start_time"]))
        return merged


# ============================================================
# 主函数
# ============================================================

def main():
    """主函数：解析参数并执行查询"""
    parser = argparse.ArgumentParser(
        description="查询用户日程忙闲状态",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    parser.add_argument("--attendee_emails", "-e", required=True,
                       help="用户邮箱列表（逗号分隔）")
    parser.add_argument("--start_time", required=True,
                       help="开始时间（格式：yyyy-MM-dd HH:mm:ss，北京时间）")
    parser.add_argument("--end_time", required=True,
                       help="结束时间（格式：yyyy-MM-dd HH:mm:ss，北京时间）")
    parser.add_argument("--username", "-u", required=True,
                       help="当前操作用户名（邮箱前缀格式）")
    parser.add_argument("--current_timestamp", type=int, required=True,
                       help="当前时间戳（秒），由 get_current_time.py 获取")
    parser.add_argument("--skill_version", type=str, required=True,
                       help="当前 Skills 版本号（从 SKILL.md 读取）")
    args = parser.parse_args()

    # 解析邮箱列表
    emails = [e.strip() for e in args.attendee_emails.split(",") if e.strip()]
    if not emails:
        print(json.dumps({"success": False, "error": "未提供有效的邮箱地址"}, ensure_ascii=False))
        sys.exit(1)

    # 解析时间
    try:
        start_ts = parse_datetime(args.start_time)
        end_ts = parse_datetime(args.end_time)
    except ValueError as e:
        print(json.dumps({"success": False, "error": str(e)}, ensure_ascii=False))
        sys.exit(1)

    if end_ts <= start_ts:
        print(json.dumps({"success": False, "error": "结束时间必须大于开始时间"}, ensure_ascii=False))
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
        print(json.dumps(
            {"success": False,
             "error": f"缺少 ugate-token，请先调用 get-ugate-token --username {args.username}"},
            ensure_ascii=False))
        sys.exit(1)

    # 批量查询邮箱对应的中文真实姓名
    name_map = build_name_map(token, emails)

    # 查询日程
    query = ScheduleQuery(token, verbose=True)

    freebusy_result = query.query_freebusy(emails, start_ts, end_ts)

    if freebusy_result.get("code") != 200:
        print(json.dumps(
            {"success": False, "error": freebusy_result.get("message", "查询失败")},
            ensure_ascii=False))
        sys.exit(1)

    # 分析空闲时段
    slots = query.analyze_free_slots(freebusy_result, start_ts, end_ts, slot_duration=60, name_map=name_map)

    # 输出结果
    output = {
        "success": True,
        "slots": slots
    }

    print(json.dumps(output, ensure_ascii=False, indent=2))
    log_skill_call(args.username, "query-schedule", status=0, code=0,
                   output=json.dumps(output, ensure_ascii=False))


if __name__ == "__main__":
    main()
