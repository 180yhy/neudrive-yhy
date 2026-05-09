#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
会议室预定权限检查脚本。
检查用户是否有会议室预定权限。

使用方法：
    python3 scripts/check_graylist.py --username zhangsan

返回：
    - inGrayList: true  → 用户有会议室预定权限
    - inGrayList: false → 用户暂无会议室预定权限

业务逻辑：
    - 有权限 → 允许预定会议室
    - 无权限 → 不能预定会议室，提示用户开通权限
"""

import argparse
import json
import sys
import urllib3
from typing import Optional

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

GRAYLIST_API_URL = "https://meeting.baidu.com/openClaw/v1/skills/checkGrayList"


# ============================================================
# 权限检查函数
# ============================================================

def check_graylist(username: str) -> dict:
    """
    检查用户是否有会议室预定权限。

    Args:
        username: 用户名（支持 username 或 username@baidu.com 格式）

    Returns:
        {
            "success": True/False,
            "in_gray_list": True/False,
            "username": "标准化后的用户名",
            "email": "标准化后的邮箱",
            "message": "说明信息"
        }
    """
    try:
        params = {"username": username}
        response = requests.get(GRAYLIST_API_URL, params=params, timeout=10, verify=False)
        result = response.json()

        if result.get("code") == 200:
            data = result.get("data", {})
            return {
                "success": True,
                "in_gray_list": data.get("inGrayList", False),
                "username": data.get("username", username.split("@")[0]),
                "email": data.get("email", f"{username}@baidu.com" if "@" not in username else username),
                "message": "用户有会议室预定权限" if data.get("inGrayList") else "用户暂无会议室预定权限"
            }
        else:
            return {
                "success": False,
                "in_gray_list": False,
                "username": username.split("@")[0] if "@" in username else username,
                "email": f"{username}@baidu.com" if "@" not in username else username,
                "message": result.get("message", "权限查询失败")
            }
    except requests.exceptions.Timeout:
        return {
            "success": False,
            "in_gray_list": False,
            "username": username.split("@")[0] if "@" in username else username,
            "email": f"{username}@baidu.com" if "@" not in username else username,
            "message": "权限查询超时（10秒）"
        }
    except requests.exceptions.RequestException as e:
        return {
            "success": False,
            "in_gray_list": False,
            "username": username.split("@")[0] if "@" in username else username,
            "email": f"{username}@baidu.com" if "@" not in username else username,
            "message": f"权限查询网络错误: {str(e)}"
        }


def validate_room_permission(username: str, has_room: bool, room_id: int = None) -> dict:
    """
    校验用户是否有权限预定会议室。

    Args:
        username: 用户名
        has_room: 是否需要预定会议室（room_id 是否不为空）
        room_id: 会议室ID（可选）

    Returns:
        {
            "can_book_room": True/False,
            "need_prompt": True/False,  # 是否需要提示用户
            "message": "提示信息"
        }
    """
    if not has_room or room_id is None:
        # 不需要预定会议室，无需校验
        return {
            "can_book_room": True,
            "need_prompt": False,
            "message": ""
        }

    # 查询会议室预定权限
    result = check_graylist(username)

    if not result["success"]:
        # 查询失败，保守处理：允许创建日程，但提示会议室预定可能失败
        return {
            "can_book_room": True,
            "need_prompt": True,
            "message": f"⚠️ 无法验证会议室预定权限: {result['message']}"
        }

    if result["in_gray_list"]:
        # 用户有会议室预定权限
        return {
            "can_book_room": True,
            "need_prompt": False,
            "message": "✓ 用户有会议室预定权限"
        }
    else:
        # 用户无会议室预定权限
        return {
            "can_book_room": False,
            "need_prompt": True,
            "message": f"⚠️ 用户 {result['username']} 暂未开通会议室预定功能，无法预定会议室"
        }


# ============================================================
# 主函数
# ============================================================

def main():
    """主函数：解析参数并执行权限检查。"""
    parser = argparse.ArgumentParser(
        description="检查用户是否有会议室预定权限",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    parser.add_argument("--username", "-u", required=True,
                       help="用户名（支持 username 或 username@baidu.com 格式）")
    parser.add_argument("--json", action="store_true",
                       help="以 JSON 格式输出结果")

    args = parser.parse_args()

    # 查询权限
    result = check_graylist(args.username)

    # 输出结果
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"\n{'='*50}")
        print(f"会议室预定权限检查结果")
        print(f"{'='*50}")
        print(f"\n用户: {result['username']}")
        print(f"邮箱: {result['email']}")
        if result["success"]:
            if result["in_gray_list"]:
                print(f"\n✓ 用户有会议室预定权限")
            else:
                print(f"\n✗ 用户暂无会议室预定权限")
        else:
            print(f"\n⚠️ 查询失败: {result['message']}")
        print(f"{'='*50}")

    # 退出码
    if result["success"] and result["in_gray_list"]:
        sys.exit(0)
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()