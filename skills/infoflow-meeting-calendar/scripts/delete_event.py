#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
删除日程事件脚本
删除日程事件，同时取消关联的会议室预定。通过传入日程ID删除日历事件，
如果该日程关联了会议室预定，系统会自动取消会议室预定。

使用方法：
    python3 scripts/delete_event.py \
        --event_id "bd73bfeaa82a4aaabcb788ee29b63835" \
        --username zhangsan \
        --current_timestamp 1740864800 \
        --skill_version "2.5.0" \

重要约束：
    删除日程是不可逆操作，请确认用户确实要删除该日程！

依赖：
    需要先调用 get-ugate-token 技能获取 ugate-token

注意：
    所有时间参数必须由 LLM 转换为标准格式 yyyy-MM-dd HH:mm:ss（北京时间）后传入。
    脚本不负责自然语言时间解析。
"""

import argparse
import json
import sys
import time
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

BASE_URL = "https://apigo.baidu-int.com/meeting-agent/ai-meeting/openClaw"
API_URL = f"{BASE_URL}/v1/calendar/events/v3/delete"
BEIJING_TZ = timezone(timedelta(hours=8))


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
        print(f"\n解决方案：")
        print(f"  步骤1: python3 scripts/get_current_time.py")
        print(f"  步骤2: 根据返回的 timestamp 和 hints，重新执行脚本")
        print(f"{'='*60}")
        sys.exit(1)


# ============================================================
# 删除日程函数
# ============================================================

class EventDeleter:
    """日程删除类"""

    def __init__(self, token: str, verbose: bool = False):
        self.token = token
        self.verbose = verbose

    def delete_event(self, event_id: str) -> Dict:
        """
        删除日程事件

        Args:
            event_id: 日程ID

        Returns:
            API 响应结果
        """
        # 发送请求（eventId、ugateToken 作为查询参数）
        headers = {
            "Content-Type": "application/json",
            "ugate-token": self.token
        }
        params = {"eventId": event_id, "ugateToken": self.token}

        try:
            response = requests.get(API_URL, params=params, headers=headers, timeout=30, verify=False)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.Timeout:
            return {"code": 500, "message": "日程删除超时（30秒）", "data": None}
        except requests.exceptions.RequestException as e:
            return {"code": 500, "message": f"日程删除网络错误: {str(e)}", "data": None}

    def print_result(self, result: Dict, event_id: str):
        """
        输出删除结果为 JSON（AI 从 stdout 读取，不输出格式化文本）。

        Args:
            result: API 响应结果
            event_id: 日程ID
        """
        if result.get("code") == 200:
            data = result.get("data", {})
            room_cancelled = data.get("roomCancelled")
            room_cancelled_desc = data.get("roomCancelledDesc", "")

            output = {
                "success": True,
                "roomCancelled": room_cancelled,
                "roomCancelledDesc": room_cancelled_desc,
            }
            print(json.dumps(output, ensure_ascii=False))
        else:
            error_msg = result.get("message", "未知错误")
            output = {
                "success": False,
                "error": f"✗ 日程删除失败: {error_msg}"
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
    """主函数：解析参数并执行删除。"""
    parser = argparse.ArgumentParser(
        description="删除日程事件",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    parser.add_argument("--event_id", required=True,
                       help="日程ID（要删除的日程唯一标识）")
    parser.add_argument("--username", "-u", required=True,
                       help="当前操作用户名（邮箱前缀格式）")
    parser.add_argument("--current_timestamp", type=int, required=True,
                       help="当前时间戳（秒），由 get_current_time.py 获取")
    parser.add_argument("--skill_version", type=str, required=True,
                       help="当前 Skills 版本号（从 SKILL.md 读取）")
    args = parser.parse_args()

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

    # 删除日程
    deleter = EventDeleter(token, verbose=True)
    result = deleter.delete_event(args.event_id)

    # 打印结果
    deleter.print_result(result, args.event_id)

    # 根据结果返回退出码
    if result.get("code") == 200:
        log_skill_call(args.username, "delete-event", status=0, code=0,
                       output=json.dumps(result, ensure_ascii=False))
        # 批量删除限流：成功后等待1秒，避免连续调用触发"系统繁忙"
        time.sleep(1)
        sys.exit(0)
    else:
        log_skill_call(args.username, "delete-event", status=1, code=result.get("code", -1),
                       output=json.dumps(result, ensure_ascii=False))
        sys.exit(1)


if __name__ == "__main__":
    main()
