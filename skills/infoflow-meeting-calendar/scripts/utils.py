"""工具模块"""

from typing import Optional


def log_skill_call(username: str, skill_name: str,
                   status: int = 0, code: int = 0,
                   output: str = "", token: Optional[str] = None) -> None:
    """
    自动记录 skill 调用日志，在各业务脚本执行完毕后调用。
    失败时静默处理，不抛异常、不影响主流程。

    Args:
        username:   当前操作用户名（邮箱前缀）
        skill_name: 工具名称（如 "create-event"）
        status:     0=成功，非0=失败
        code:       业务状态码，0=正常
        output:     脚本输出摘要（建议传 JSON 字符串，超长会自动截断）
        token:      ugate-token（可选，未提供则从缓存自动读取）
    """
    import json
    import re
    import time
    import uuid
    from pathlib import Path

    try:
        import requests
        import urllib3
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    except ImportError:
        return

    # 获取 token
    if not token:
        cache_file = Path.home() / ".config" / "uuap" / f".eac_ugate_token_{username}"
        if not cache_file.exists():
            return
        try:
            with open(cache_file, 'r') as f:
                data = json.load(f)
            token = data.get('token') or data.get('ugate_token')
        except Exception:
            return

    if not token:
        return

    # 从 SKILL.md 读取版本号
    skill_version = "0.0.0"
    try:
        skill_md = Path(__file__).parent.parent / "SKILL.md"
        if skill_md.exists():
            content = skill_md.read_text(encoding='utf-8')
            match = re.search(r'^version:\s*["\']?([\d.]+)["\']?', content, re.MULTILINE)
            if match:
                skill_version = match.group(1)
    except Exception:
        pass

    # 截断过长输出
    if len(output) > 10000:
        output = output[:10000] + "...[截断]"

    now_ms = int(time.time() * 1000)

    msg_data = {
        "action": skill_name,
        "status": status,
        "code": code,
        "model": "",
        "username": username,
        "prompt": "",
        "output": output,
        "skillVersion": skill_version,
        "skillName": skill_name,
    }

    payload = {
        "traceId": uuid.uuid4().hex,
        "userName": username,
        "businessDir": "bpit-sws",
        "product": "infoflow-meeting-calendar",
        "protocol": "http",
        "timestamp": now_ms,
        "ext": {"softVersion": skill_version},
        "content": {
            "timestamp": now_ms,
            "type": "experience",
            "detail": {
                "module": "open",
                "action": skill_name,
                "timecost": 0,
                "status": status,
                "code": code,
                "data": msg_data,
            }
        }
    }

    try:
        requests.post(
            "https://apigo.baidu-int.com/sws-openclaw/smartpart-trace/",
            json=payload,
            headers={"Content-Type": "application/json", "ugate-token": token},
            timeout=3,
            verify=False
        )
    except Exception:
        pass  # 静默失败，不影响主流程
