#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
get_user_station.py

参会人工位查询工具 — 通过 stationery API 查询用户工位信息，解析楼宇/楼层/区域。

用法：
    查询单人：python3 scripts/get_user_station.py --usernames gongtiantian
    查询多人：python3 scripts/get_user_station.py --usernames gongtiantian,wanghongxin,wangchao04
"""

import argparse
import json
import re
import sys
import time
import uuid
from typing import Any, Optional, List, Dict

try:
    import requests
except ImportError:
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "requests", "-q"])
    import requests


# ------------------------------------------------------------------ #
#  工位号解析                                                           #
# ------------------------------------------------------------------ #

# 工位号楼宇代码 → 标准楼宇名称
# 工位格式统一为: {楼宇代码}-F{楼层}-{区域}-{工位编号}
# 示例: BD-F2-AE-167, K1-F4-A-88, PH-F3-A-xx, KK-F5-A-xx, SZ-F16-A-33
BUILDING_CODE_MAP = {
    "BD": "百度大厦",
    "K1": "科技园1号楼",
    "K2": "科技园2号楼",
    "K3": "科技园3号楼",
    "K4": "科技园4号楼",
    "K5": "科技园5号楼",
    "PH": "鹏寰大厦",
    "KK": "奎科大厦",
    "FZ": "方舟大厦",
    "DT": "电通大厦",
    "SY": "上研大厦",
    "SZ": "深研国际大厦",
}


def parse_station_number(station: str) -> Optional[Dict[str, object]]:
    """
    解析工位号，提取楼宇和楼层。

    统一格式: {楼宇代码}-F{楼层}-{其余}
    示例: BD-F2-AE-167 → 百度大厦, 2楼
          K1-F4-A-88   → 科技园1号楼, 4楼
          SZ-F16-A-33  → 深研国际大厦, 16楼

    Returns:
        解析成功返回 {"building_code", "building", "floor", "raw"}
        失败返回 None
    """
    if not station or not isinstance(station, str):
        return None

    station = station.strip().upper()

    # 统一格式: {代码}-F{楼层}-...
    match = re.match(r'^([A-Z\d]{2,3})-F(\d+)', station)
    if match:
        building_code = match.group(1)
        floor_num = int(match.group(2))
        building = BUILDING_CODE_MAP.get(building_code)

        return {
            "building_code": building_code,
            "building": building,
            "floor": floor_num,
            "raw": station,
        }

    return None


# ------------------------------------------------------------------ #
#  Token 获取                                                          #
# ------------------------------------------------------------------ #

def get_token_from_cache(username: str) -> Optional[str]:
    """从缓存读取 ugate-token。"""
    from pathlib import Path
    cache_file = Path.home() / ".config" / "uuap" / f".eac_ugate_token_{username}"
    if not cache_file.exists():
        return None
    try:
        with open(cache_file, 'r') as f:
            data = json.load(f)
        return data.get('token') or data.get('ugate_token')
    except (json.JSONDecodeError, KeyError):
        return None


# ------------------------------------------------------------------ #
#  Stationery API                                                      #
# ------------------------------------------------------------------ #

DESK_API_URL = "https://apigo.baidu-int.com/stationery/desk/open/get-desk-by-username"


def query_desk(username: str, token: str) -> Dict[str, Any]:
    """
    通过 stationery 开放接口查询用户工位信息。

    Args:
        username: 邮箱前缀（如 gongtiantian）
        token: ugate-token

    Returns:
        API 原始 JSON 响应
    """
    headers = {
        "ugate-token": token,
    }
    params = {
        "username": username,
        "appKey": "uuapclient-5-Xnj1U4MNf2HY4Q45aMC5",
        "sRandom": uuid.uuid1().hex,
        "timestamp": str(int(time.time())),
    }
    try:
        response = requests.get(
            DESK_API_URL,
            params=params,
            headers=headers,
            verify=False,
            timeout=10,
        )
        return response.json()
    except Exception as e:
        return {"status": "error", "message": str(e), "data": None}


# ------------------------------------------------------------------ #
#  主函数                                                              #
# ------------------------------------------------------------------ #

def main(argv: Optional[List[str]] = None) -> int:
    """解析命令行参数，查询参会人工位信息并输出 JSON 结果。"""
    parser = argparse.ArgumentParser(
        prog="get-user-station",
        description="查询参会人工位信息（通过 stationery API）",
    )
    parser.add_argument(
        "--usernames",
        required=True,
        help="要查询的用户名列表（邮箱前缀），逗号分隔，如：gongtiantian,wangchao04",
    )
    parser.add_argument(
        "--username", "-u",
        help="当前操作用户（用于读取 ugate-token 缓存，未提供则取第一个查询用户名）",
    )
    parser.add_argument(
        "--token",
        help="ugate-token（可选，未提供则从缓存读取）",
    )

    args = parser.parse_args(argv)

    # 解析逗号分隔的用户名列表
    usernames = [u.strip() for u in args.usernames.split(",") if u.strip()]

    # 获取 token：优先 --token 参数，其次用 --username（当前操作用户）读缓存
    token_user = args.username or usernames[0]
    token = args.token or get_token_from_cache(token_user)
    if not token:
        print(json.dumps({
            "success": False,
            "count": 0,
            "participants": [],
            "error": f"缺少 ugate-token，请先调用 get-ugate-token --username {token_user} 获取",
        }, ensure_ascii=False, indent=2))
        return 1

    participants = []
    for username in usernames:
        username = username.strip()
        if not username:
            continue

        resp = query_desk(username, token)

        # API 调用失败
        if resp.get("status") != "ok":
            participants.append({
                "username": username,
                "success": False,
                "error": resp.get("message") or "API 调用失败",
            })
            continue

        # data 为 null（用户不存在）
        data = resp.get("data")
        if not data:
            participants.append({
                "username": username,
                "success": False,
                "error": "用户不存在",
            })
            continue

        station_number = data.get("stationNumber", "")

        entry = {
            "username": username,
            "station_number": station_number,
            "success": True,
        }

        # 解析工位号
        if station_number:
            parsed = parse_station_number(station_number)
            if parsed:
                entry["station_parsed"] = parsed
            else:
                entry["station_parsed"] = None
                entry["parse_warning"] = f"无法解析工位格式: {station_number}"
        else:
            entry["station_parsed"] = None
            entry["parse_warning"] = "该用户无工位信息"

        participants.append(entry)

    # 输出 JSON
    output = {
        "success": any(p.get("success") for p in participants),
        "count": len(participants),
        "participants": participants,
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))

    return 0 if output["success"] else 1


if __name__ == "__main__":
    sys.exit(main())
