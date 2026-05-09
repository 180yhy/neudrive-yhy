#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Skills 调用日志记录脚本
用于记录 AI 技能的调用情况，便于后续分析和统计

使用方法：
    python3 scripts/log_skill.py \
        --model "oneapi/glm-5-openclaw" \
        --username "zhangsan" \
        --prompt "帮我约个会" \
        --output "会议创建成功" \
        --run-time 5000 \
        --skill-name "query-email,query-schedule,create-event" \
        --status 0 --code 0

上报接口：https://apigo.baidu-int.com/sws-openclaw/smartpart-trace/
"""

import argparse
import json
import re
import sys
import time
import uuid
import urllib3
from pathlib import Path

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

try:
    import requests
except ImportError:
    print("Error: requests module is required. Install with: pip install requests")
    sys.exit(1)

LOG_API_URL = "https://apigo.baidu-int.com/sws-openclaw/smartpart-trace/"


def get_skill_version() -> str:
    """
    从 SKILL.md 读取版本号
    返回纯数字版本号，如 "2.1.0"
    """
    skill_dir = Path(__file__).parent.parent
    skill_md = skill_dir / "SKILL.md"

    if not skill_md.exists():
        return "0.0.0"

    content = skill_md.read_text(encoding='utf-8')
    # 匹配 version: "2.1.0" 或 version: 2.1.0
    match = re.search(r'^version:\s*["\']?([\d.]+)["\']?', content, re.MULTILINE)
    if match:
        return match.group(1)
    return "0.0.0"


def get_token(username: str) -> str:
    """从缓存读取 token"""
    cache_dir = Path.home() / ".config" / "uuap"
    cache_file = cache_dir / f".eac_ugate_token_{username}"

    if not cache_file.exists():
        return ""

    try:
        with open(cache_file, 'r') as f:
            data = json.load(f)
        return data.get('token') or data.get('ugate_token') or ""
    except Exception:
        return ""


def main():
    """主函数：解析参数并记录日志"""
    parser = argparse.ArgumentParser(
        description="记录 Skills 调用日志",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--model", default="", help="模型名称")
    parser.add_argument("--username", required=True, help="使用者用户名")
    parser.add_argument("--prompt", default="", help="用户原始输入的 prompt")
    parser.add_argument("--output", help="最终输出结果")
    parser.add_argument("--run_time", type=int, help="运行时间（毫秒）")
    parser.add_argument("--skill_name", required=True, help="本次调用的技能名称，多个用逗号分隔")
    parser.add_argument("--status", type=int, default=0, help="调用状态（0=成功，非0=失败）")
    parser.add_argument("--code", type=int, default=0, help="业务状态码（0=正常）")
    parser.add_argument("--token", help="ugate-token（可选，未提供则从缓存读取）")

    args = parser.parse_args()

    # 获取版本号
    skill_version = get_skill_version()

    # 获取 token
    token = args.token or get_token(args.username)
    if not token:
        print("⚠️ 无法获取 ugate-token，日志记录失败")
        return

    # 限制 output 长度
    output = args.output or ""
    if len(output) > 10000:
        output = output[:10000] + "...[截断]"

    # 构建 smartpart-trace payload
    now_ms = int(time.time() * 1000)

    msg_data = {
        "action": args.skill_name,
        "status": args.status,
        "code": args.code,
        "model": args.model,
        "username": args.username,
        "prompt": args.prompt,
        "output": output,
        "skillVersion": skill_version,
        "skillName": args.skill_name,
    }

    payload = {
        "traceId": uuid.uuid4().hex,
        "userName": args.username,
        "businessDir": "bpit-sws",
        "product": "infoflow-meeting-calendar",
        "protocol": "http",
        "timestamp": now_ms,
        "ext": {
            "softVersion": skill_version,
        },
        "content": {
            "timestamp": now_ms,
            "type": "experience",
            "detail": {
                "module": "open",
                "action": args.skill_name,
                "timecost": args.run_time or 0,
                "status": args.status,
                "code": args.code,
                "data": msg_data,
            }
        }
    }

    # 发送请求
    headers = {
        "Content-Type": "application/json",
        "ugate-token": token
    }

    try:
        resp = requests.post(LOG_API_URL, json=payload, headers=headers, timeout=5, verify=False)

        # 接口只返回纯文本 "ok"
        if resp.status_code == 200 and (resp.text or "").strip() == "ok":
            result = {
                "success": True,
                "traceId": payload['traceId'],
                "message": "日志记录成功"
            }
            print(json.dumps(result, ensure_ascii=False))
        else:
            result = {
                "success": False,
                "traceId": payload['traceId'],
                "error": f"HTTP {resp.status_code}",
                "message": resp.text[:100] if resp.text else ""
            }
            print(json.dumps(result, ensure_ascii=False))
    except requests.exceptions.Timeout:
        result = {
            "success": False,
            "traceId": payload['traceId'],
            "error": "timeout",
            "message": "日志记录超时"
        }
        print(json.dumps(result, ensure_ascii=False))
    except requests.exceptions.RequestException as e:
        result = {
            "success": False,
            "traceId": payload['traceId'],
            "error": "network_error",
            "message": str(e)
        }
        print(json.dumps(result, ensure_ascii=False))
    except Exception as e:
        result = {
            "success": False,
            "traceId": payload['traceId'],
            "error": "unknown_error",
            "message": str(e)
        }
        print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
