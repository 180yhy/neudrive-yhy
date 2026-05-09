#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
查询会议室忙闲脚本
查询指定时间段内指定楼宇的空闲会议室列表

使用方法：
    python3 scripts/query_room.py --building "百度大厦" \
        --start_time "2026-03-20 14:00:00" --end_time "2026-03-20 15:00:00" \
        --username zhangsan

依赖：
    需要先调用 get-ugate-token 技能获取 ugate-token

注意：
    所有时间参数必须由 LLM 转换为标准格式 yyyy-MM-dd HH:mm:ss（北京时间）后传入。
    脚本不负责自然语言时间解析。
"""

import argparse
import json
import re
import sys
import urllib3
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional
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
ROOM_OPEN_HOUR = 8
ROOM_CLOSE_HOUR = 22


# ============================================================
# 会议室智能排序
# ============================================================

def extract_floor_from_room(floor_name: str) -> Optional[int]:
    """从会议室 floorName 字段提取楼层数字。如 'F5' → 5, 'F12' → 12"""
    if not floor_name:
        return None
    match = re.match(r'F(\d+)', floor_name, re.IGNORECASE)
    return int(match.group(1)) if match else None


def smart_sort_rooms(rooms: List[Dict[str, Any]], organizer_floor: Optional[int],
                     attendee_count: Optional[int], top_n: int = 5) -> tuple:
    """
    综合评分排序：容量匹配度(80%) + 楼层距离(20%)

    策略：
        1. 硬过滤（下限）：排除容量 < attendee_count 的会议室（坐不下）
        2. 硬过滤（上限）：优先排除容量 > 4×attendee_count 的严重超大会议室；
           若过滤后仍无结果，则放开上限限制（保底）
        3. 容量评分（满分100）：
           - 最优容量比：1.0 ~ 1.3（刚好坐得下，略有余量）→ 满分 100
           - 次优容量比：1.3 ~ 2.0（有余量但不浪费）→ 线性衰减到 70 分
           - 超出 2.0（容量偏大）→ 每 +0.5 扣 10 分
        4. 楼层评分（满分100）：
           - 同楼层满分100，每差一层扣 10 分
        5. 综合评分 = 容量评分 × 0.8 + 楼层评分 × 0.2
        6. 按综合评分降序排序（分数越高越好）

    容量评分示例（参会人数 6 人）：
        6人:  ratio=1.0,  最优区间 → 100分
        7人:  ratio=1.17, 最优区间 → 100分
        8人:  ratio=1.33, 次优区间 → 98分
        9人:  ratio=1.5,  次优区间 → 88分
        12人: ratio=2.0,  次优区间 → 70分
        15人: ratio=2.5,  超出区间 → 60分
        20人: ratio=3.33, 超出区间 → 43分

    Args:
        rooms: 会议室列表（API 原始数据）
        organizer_floor: 组织者所在楼层（None 则跳过楼层排序）
        attendee_count: 参会人数（None 则跳过容量过滤和分层）
        top_n: 返回前 N 个推荐结果

    Returns:
        (sorted_rooms, total_available) 元组：
        - sorted_rooms: 排序后的会议室列表（最多 top_n 个）
        - total_available: 满足容量要求的会议室总数（用于告知 AI 是否还有更多可选）
    """
    # 容量上限倍数：超过 N 的 4 倍视为严重超大，硬过滤
    MAX_CAP_RATIO = 4

    # 硬过滤（下限）：容量不足的不推荐
    if attendee_count is not None and attendee_count > 0:
        rooms = [r for r in rooms if (r.get("capacity", 0) or 0) >= attendee_count]

    # 硬过滤（上限）：容量严重超大的不推荐（如3人会议不推80人培训室）
    # 若过滤后无结果则放开上限（保底，总比没有好）
    if attendee_count is not None and attendee_count > 0:
        max_cap = attendee_count * MAX_CAP_RATIO
        capped = [r for r in rooms if (r.get("capacity", 0) or 0) <= max_cap]
        if capped:
            rooms = capped
        # else: 无合适会议室，保留全部（放开上限兜底）

    total_available = len(rooms)

    def get_floor_distance(room: Dict[str, Any]) -> int:
        if organizer_floor is None:
            return 0
        room_floor = extract_floor_from_room(room.get("floorName", ""))
        if room_floor is None:
            return 999  # 无法解析楼层的排到最后
        return abs(room_floor - organizer_floor)

    def calculate_capacity_score(capacity_ratio: float) -> float:
        """
        容量评分（满分100）：
        - 最优区间 1.0 ~ 1.3：满分 100
        - 次优区间 1.3 ~ 2.0：线性衰减到 70
        - 超出 2.0：每 +0.5 扣 10 分
        """
        if capacity_ratio <= 1.3:
            # 最优区间：满分
            return 100.0
        elif capacity_ratio <= 2.0:
            # 次优区间：线性衰减 100 → 70
            # 每 0.1 衰减约 4.29 分
            return 100.0 - (capacity_ratio - 1.3) * (30.0 / 0.7)
        else:
            # 超出区间：每 +0.5 扣 10 分
            return max(0.0, 70.0 - (capacity_ratio - 2.0) * 20.0)

    def calculate_score(capacity: int, floor_dist: int) -> float:
        # 无参会人数时，仅按楼层排序
        if attendee_count is None or attendee_count <= 0:
            return 100.0 - floor_dist * 10

        # 容量评分
        capacity_ratio = capacity / attendee_count
        capacity_score = calculate_capacity_score(capacity_ratio)

        # 楼层评分（满分100）
        floor_score = max(0.0, 100.0 - floor_dist * 10)

        # 8:2 权重
        return capacity_score * 0.8 + floor_score * 0.2

    for room in rooms:
        capacity = room.get("capacity", 0) or 0
        floor_dist = get_floor_distance(room)
        room["_score"] = calculate_score(capacity, floor_dist)
        room["_floor_dist"] = floor_dist

    # 按综合评分降序排序（分数越高越好），评分相同则按楼层距离升序，再按容量升序
    rooms.sort(key=lambda r: (-r["_score"], r["_floor_dist"], r.get("capacity", 0)))

    # 清理临时字段
    for r in rooms:
        r.pop("_score", None)
        r.pop("_floor_dist", None)

    return rooms[:top_n], total_available


# ============================================================
# 会议室空闲时段推荐
# ============================================================

def merge_free_time_ranges(free_ranges: List[Dict[str, Any]]) -> List[tuple]:
    """
    将 API 返回的30分钟离散空闲时段合并为连续时段。

    Args:
        free_ranges: API 返回的 freeTimeRanges 列表，每项含 startTime / endTime（毫秒）

    Returns:
        合并后的连续时段列表 [(start_sec, end_sec), ...]（秒级）
    """
    if not free_ranges:
        return []

    slots = []
    for r in free_ranges:
        start_ms = r.get("startTime", 0)
        end_ms = r.get("endTime", 0)
        if start_ms and end_ms and end_ms > start_ms:
            slots.append((start_ms // 1000, end_ms // 1000))

    if not slots:
        return []

    slots.sort(key=lambda x: x[0])

    merged = [slots[0]]
    for start, end in slots[1:]:
        prev_start, prev_end = merged[-1]
        if start <= prev_end:
            merged[-1] = (prev_start, max(prev_end, end))
        else:
            merged.append((start, end))

    return merged


def align_to_30min_boundary(ts_seconds: int) -> int:
    """
    将时间戳向上取整到最近的 :00 或 :30 分钟边界。

    Args:
        ts_seconds: 秒级时间戳

    Returns:
        对齐后的秒级时间戳
    """
    dt = datetime.fromtimestamp(ts_seconds, tz=BEIJING_TZ)
    minute = dt.minute
    second = dt.second

    if second == 0 and (minute == 0 or minute == 30):
        return ts_seconds

    if minute < 30:
        aligned = dt.replace(minute=30, second=0, microsecond=0)
    else:
        aligned = (dt + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)

    return int(aligned.timestamp())


def get_working_hours_range(reference_ts: int) -> tuple:
    """
    获取指定时间戳所在日期的工作时间范围（08:00-22:00 北京时间）。

    Args:
        reference_ts: 参考时间戳（秒），用于确定日期

    Returns:
        (day_open_ts, day_close_ts) 秒级时间戳元组
    """
    dt = datetime.fromtimestamp(reference_ts, tz=BEIJING_TZ)
    day_open = dt.replace(hour=ROOM_OPEN_HOUR, minute=0, second=0, microsecond=0)
    day_close = dt.replace(hour=ROOM_CLOSE_HOUR, minute=0, second=0, microsecond=0)
    return int(day_open.timestamp()), int(day_close.timestamp())


def recommend_available_times(
    rooms: List[Dict[str, Any]],
    requested_start: int,
    requested_end: int,
    current_timestamp: int,
    attendee_count: Optional[int],
    organizer_floor: Optional[int],
    meeting_duration: int,
    building: str,
    top_n: int = 3
) -> List[Dict[str, Any]]:
    """
    当请求时段无空闲会议室时，基于全天 freeTimeRanges 数据推荐最近的可用时段。

    策略：
        1. 容量硬过滤：排除 capacity < attendee_count 的房间
        2. 合并每个房间的 freeTimeRanges 为连续时段
        3. 裁剪：过滤掉当前时间之前的时段、工作时间之外的时段
        4. 找到 >= meeting_duration 的连续空闲窗口，生成候选时段
        5. 按时段分组，每组用 smart_sort_rooms 选最优房间
        6. 按与原始请求时间的距离排序，返回 top_n 个推荐

    Args:
        rooms: 从 API 获取的全天会议室列表（含 freeTimeRanges）
        requested_start: 用户原始请求的开始时间戳（秒）
        requested_end: 用户原始请求的结束时间戳（秒）
        current_timestamp: 当前真实时间戳（秒），用于过滤过期时段
        attendee_count: 参会人数（用于容量过滤）
        organizer_floor: 组织者楼层（用于房间排序）
        meeting_duration: 会议时长（秒）
        building: 楼宇名称（用于 location 拼接）
        top_n: 返回推荐数量上限

    Returns:
        推荐列表，每项包含 start, end, time_display, room 信息
    """
    # 容量硬过滤（下限）：坐不下的排除
    if attendee_count is not None and attendee_count > 0:
        filtered_rooms = [r for r in rooms if (r.get("capacity", 0) or 0) >= attendee_count]
    else:
        filtered_rooms = list(rooms)

    # 容量硬过滤（上限）：严重超大的排除（如3人会议不推80人培训室）
    # 若过滤后无结果则放开上限（保底）
    if attendee_count is not None and attendee_count > 0:
        max_cap = attendee_count * 4
        capped = [r for r in filtered_rooms if (r.get("capacity", 0) or 0) <= max_cap]
        if capped:
            filtered_rooms = capped
        # else: 无合适会议室，保留全部（放开上限兜底）

    if not filtered_rooms:
        return []

    # 当天工作时间范围
    day_open_ts, day_close_ts = get_working_hours_range(requested_start)

    # 收集所有候选时段：{ (start, end): [room1, room2, ...] }
    slot_rooms = defaultdict(list)

    for room in filtered_rooms:
        merged_periods = merge_free_time_ranges(room.get("freeTimeRanges", []))

        for period_start, period_end in merged_periods:
            # 裁剪到工作时间
            effective_start = max(period_start, day_open_ts)
            effective_end = min(period_end, day_close_ts)

            # 裁剪到当前时间之后（不推荐过期时段）
            effective_start = max(effective_start, current_timestamp)

            # 对齐到30分钟边界
            aligned_start = align_to_30min_boundary(effective_start)

            # 检查对齐后是否还有足够时长
            if aligned_start + meeting_duration > effective_end:
                # 对齐后不够，尝试用原始起点
                if effective_start + meeting_duration > effective_end:
                    continue
                aligned_start = effective_start

            # 在此空闲段内，找最接近原始请求时间的起点
            latest_possible_start = effective_end - meeting_duration
            # 理想起点：最接近 requested_start 的对齐时间
            if requested_start >= aligned_start and requested_start <= latest_possible_start:
                best_start = align_to_30min_boundary(requested_start)
                if best_start > latest_possible_start:
                    best_start = aligned_start
            elif requested_start < aligned_start:
                best_start = aligned_start
            else:
                best_start = align_to_30min_boundary(latest_possible_start)
                if best_start + meeting_duration > effective_end:
                    best_start = aligned_start

            slot_end = best_start + meeting_duration

            # 跳过与原始请求完全重叠的时段（该时段已知不可用）
            if best_start == requested_start and slot_end == requested_end:
                continue

            # 最终校验：必须在当前时间之后且在工作时间内
            if best_start < current_timestamp or slot_end > day_close_ts:
                continue

            slot_rooms[(best_start, slot_end)].append(room)

    if not slot_rooms:
        return []

    # 对每个候选时段，用 smart_sort_rooms 选最优房间
    recommendations = []
    for (slot_start, slot_end), available_rooms in slot_rooms.items():
        # 复制 room dict 避免 smart_sort_rooms 的临时字段污染原数据
        room_copies = [dict(r) for r in available_rooms]
        sorted_rooms, _ = smart_sort_rooms(room_copies, organizer_floor, attendee_count, top_n=1)

        if sorted_rooms:
            best_room = sorted_rooms[0]
            distance = abs(slot_start - requested_start)

            # 拼接 location
            floor_name = best_room.get("floorName", "")
            description = best_room.get("description", "")
            location = _build_location(building, floor_name, description)

            start_dt = datetime.fromtimestamp(slot_start, tz=BEIJING_TZ)
            end_dt = datetime.fromtimestamp(slot_end, tz=BEIJING_TZ)

            recommendations.append({
                "start": slot_start,
                "end": slot_end,
                "start_time": start_dt.strftime("%Y-%m-%d %H:%M:%S"),
                "end_time": end_dt.strftime("%Y-%m-%d %H:%M:%S"),
                "time_display": f"{start_dt.strftime('%H:%M')}-{end_dt.strftime('%H:%M')}",
                "distance": distance,
                "room": {
                    "id": best_room.get("id"),
                    "roomName": best_room.get("roomName", ""),
                    "capacity": best_room.get("capacity"),
                    "floorName": floor_name,
                    "location": location
                }
            })

    # 按与原始请求时间的距离排序
    recommendations.sort(key=lambda x: x["distance"])

    # 清理临时字段，返回 top_n
    for rec in recommendations:
        rec.pop("distance", None)
        rec.pop("start", None)
        rec.pop("end", None)

    return recommendations[:top_n]


def format_recommendation_output(
    recommendations: List[Dict[str, Any]],
    requested_start_str: str,
    requested_end_str: str,
    building: str
) -> Dict[str, Any]:
    """将时段推荐结果格式化为 JSON 输出。"""
    formatted_recs = []
    for i, rec in enumerate(recommendations, 1):
        formatted_recs.append({
            "rank": i,
            "time_display": rec["time_display"],
            "room": rec["room"]
        })

    return {
        "success": True,
        "no_room_for_requested_time": True,
        "recommendation_count": len(formatted_recs),
        "recommendations": formatted_recs
    }


def parse_rooms_from_response(result: Dict) -> List[Dict[str, Any]]:
    """从 API 响应中解析会议室列表。"""
    data = result.get("data")
    if isinstance(data, list):
        return data
    elif isinstance(data, dict):
        return data.get("rooms", [])
    return []


def _build_location(building: str, floor_name: str, description: str) -> str:
    """拼接会议室完整地点字符串。"""
    if floor_name and description:
        suffix = f"{floor_name}-{description}"
    elif floor_name:
        suffix = floor_name
    elif description:
        suffix = f"-{description}"
    else:
        suffix = ""
    return f"{building}{suffix}"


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
# 会议室查询类
# ============================================================

class RoomQuery:
    """会议室查询类"""

    def __init__(self, token: str, verbose: bool = False):
        """初始化会议室查询实例"""
        self.token = token
        self.base_url = BASE_URL
        self.verbose = verbose

    def query_free_rooms(self, build_name: str, username: str,
                        start_time: int, end_time: int) -> Dict:
        """
        查询空闲会议室

        Args:
            start_time: 开始时间戳（秒）
            end_time: 结束时间戳（秒）

        注意: /ai/skill/* 系列接口接收毫秒级时间戳，需要 * 1000 转换
        """
        url = f"{self.base_url}/ai/skill/free/query"
        headers = {
            "ugate-token": self.token,
            "Content-Type": "application/json"
        }
        # ⚠️ /ai/skill/* 接口要求毫秒时间戳，内部统一秒级，此处转换
        payload = {
            "buildName": build_name,
            "username": username,
            "startTime": start_time * 1000,
            "endTime": end_time * 1000
        }

        try:
            response = requests.post(url, json=payload, headers=headers, timeout=30, verify=False)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            return {"code": 500, "message": f"查询空闲会议室失败: {str(e)}", "data": None}


# ============================================================
# 主函数
# ============================================================

def main():
    """主函数：解析参数并执行查询"""
    parser = argparse.ArgumentParser(
        description="查询空闲会议室",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    parser.add_argument("--building", "-b", required=True,
                       help="楼宇名称（标准名称，如：百度大厦、科技园1号楼）")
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
    parser.add_argument("--organizer_floor", type=int, default=None,
                       help="组织者所在楼层（由 get_user_station.py 解析工位获取），"
                            "用于按楼层距离排序推荐")
    parser.add_argument("--attendee_count", type=int, default=None,
                       help="参会人数，用于按容量匹配度排序推荐")
    parser.add_argument("--min_capacity", type=int, default=0,
                       help="最小容量要求")
    parser.add_argument("--recommend_time", action="store_true",
                       help="当请求时段无空闲会议室时，自动推荐临近可用时段（最多3个）")

    args = parser.parse_args()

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

    # 查询会议室
    query = RoomQuery(token, verbose=True)

    result = query.query_free_rooms(args.building, args.username, start_ts, end_ts)

    if result.get("code") != 200:
        print(json.dumps({"success": False, "error": result.get("message", "查询失败")}, ensure_ascii=False))
        sys.exit(1)

    # 解析会议室列表
    rooms = parse_rooms_from_response(result)

    if not rooms:
        # 时段推荐模式：当请求时段无空闲会议室时，
        # 用全天工作时间重新查询并推荐临近可用时段
        if args.recommend_time:
            day_open_ts, day_close_ts = get_working_hours_range(start_ts)
            wide_result = query.query_free_rooms(args.building, args.username, day_open_ts, day_close_ts)

            wide_rooms = []
            if wide_result.get("code") == 200:
                wide_rooms = parse_rooms_from_response(wide_result)

            recommendations = []
            if wide_rooms:
                meeting_duration = end_ts - start_ts
                recommendations = recommend_available_times(
                    wide_rooms, start_ts, end_ts,
                    real_timestamp, args.attendee_count,
                    args.organizer_floor, meeting_duration,
                    args.building, top_n=3
                )

            output = format_recommendation_output(
                recommendations, args.start_time, args.end_time, args.building
            )
            print(json.dumps(output, ensure_ascii=False, indent=2))
            log_skill_call(args.username, "query-room", status=0, code=0)
            sys.exit(0)
        else:
            print(json.dumps(
                {"success": True, "total_available": 0, "has_more": False, "rooms": []},
                ensure_ascii=False))
            log_skill_call(args.username, "query-room", status=0, code=0)
            sys.exit(0)

    # 按容量筛选
    if args.min_capacity > 0:
        rooms = [r for r in rooms if r.get("capacity", 0) >= args.min_capacity]

    # 智能排序：根据楼层距离 + 容量匹配度排序，返回 Top 5
    total_available = len(rooms)  # 默认值：筛选后的总数
    use_smart_sort = args.organizer_floor is not None or args.attendee_count is not None
    if use_smart_sort:
        rooms, total_available = smart_sort_rooms(rooms, args.organizer_floor, args.attendee_count, top_n=5)
    else:
        # 无智能排序参数时，按容量升序
        rooms.sort(key=lambda x: x.get("capacity", 0))

    # 输出结果
    formatted_rooms = []
    for room in rooms:
        room_name = room.get("roomName", "")
        floor_name = room.get("floorName", "")
        description = room.get("description", "")
        location = _build_location(args.building, floor_name, description)

        formatted_rooms.append({
            "id": room.get("id"),
            "roomName": room_name,
            "floorName": floor_name,
            "capacity": room.get("capacity"),
            "location": location
        })

    output = {
        "success": True,
        "total_available": total_available,
        "has_more": total_available > len(formatted_rooms),
        "rooms": formatted_rooms
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))
    log_skill_call(args.username, "query-room", status=0, code=0,
                   output=json.dumps(output, ensure_ascii=False))


if __name__ == "__main__":
    main()