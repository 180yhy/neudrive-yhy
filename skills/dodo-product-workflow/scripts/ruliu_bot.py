#!/usr/bin/env python3
"""
如流机器人 - 获取 access_token + 发送单聊/群聊消息

环境变量配置:
    RULIU_APP_KEY      - 机器人 app_key（企业后台 > 应用中心获取）
    RULIU_APP_SECRET   - 机器人 app_secret
    RULIU_API_BASE     - 开放平台地址（默认线上环境）

使用示例:
    # 发送文本消息到个人
    python ruliu_bot.py send --to yuhuiyan --text "Hello from Dodo!"

    # 发送消息到多人
    python ruliu_bot.py send --to "user1|user2" --text "通知内容"

    # 仅获取 token（调试用）
    python ruliu_bot.py token
"""

import os
import sys
import json
import hashlib
import time
import argparse
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

# ========== 配置 ==========

# 如流开放平台各环境地址
ENVS = {
    "online": "http://apiin.im.baidu.com",
    "preonline": "http://xplatform-preonline.dev.weiyun.baidu.com/open-plat/api/devp",
    "stable": "http://xplatform-stable.dev.weiyun.baidu.com/open-plat/api/devs",
}

DEFAULT_ENV = "online"

# Token 缓存（进程内）
_token_cache = {"token": None, "expire_at": 0}


def get_config():
    """从 config.json 或环境变量获取配置"""
    # 优先从 config.json 读取
    config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")
    app_key = ""
    app_secret = ""
    api_base = ENVS[DEFAULT_ENV]

    if os.path.exists(config_path):
        with open(config_path, "r") as f:
            cfg = json.load(f)
            app_key = cfg.get("app_key", "")
            app_secret = cfg.get("app_secret", "")
            api_base = cfg.get("api_base", api_base)

    # 环境变量覆盖
    app_key = os.environ.get("RULIU_APP_KEY", app_key)
    app_secret = os.environ.get("RULIU_APP_SECRET", app_secret)
    api_base = os.environ.get("RULIU_API_BASE", api_base)

    if not app_key or not app_secret:
        print("错误: 请设置 config.json 或环境变量 RULIU_APP_KEY / RULIU_APP_SECRET")
        print("获取方式: 企业后台 > 应用中心 > 你的机器人 > 凭证与基础信息")
        sys.exit(1)

    return app_key, app_secret, api_base


def http_post(url, data, headers=None):
    """发送 HTTP POST 请求"""
    body = json.dumps(data).encode("utf-8")
    req_headers = {"Content-Type": "application/json; charset=utf-8"}
    if headers:
        req_headers.update(headers)

    req = Request(url, data=body, headers=req_headers, method="POST")
    try:
        with urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except HTTPError as e:
        error_body = e.read().decode("utf-8") if e.fp else ""
        print(f"HTTP Error {e.code}: {error_body}")
        raise
    except URLError as e:
        print(f"URL Error: {e.reason}")
        raise


def get_app_access_token(app_key=None, app_secret=None, api_base=None):
    """
    获取 app_access_token

    注意: app_secret 需要做 strlower(md5hex(app_secret)) 转换
    返回的 token 格式为 at_xxxxxx，使用时需添加 Bearer- 前缀
    """
    global _token_cache

    # 检查缓存是否有效（提前60s过期）
    if _token_cache["token"] and time.time() < _token_cache["expire_at"] - 60:
        return _token_cache["token"]

    if not app_key:
        app_key, app_secret, api_base = get_config()

    # app_secret 需要 md5 签名: strlower(md5hex(app_secret))
    secret_md5 = hashlib.md5(app_secret.encode("utf-8")).hexdigest().lower()

    url = f"{api_base}/api/v1/auth/app_access_token"
    payload = {
        "app_key": app_key,
        "app_secret": secret_md5,
    }

    print(f"[Token] 正在获取 app_access_token ...")
    resp = http_post(url, payload)

    if resp.get("code") == "ok" and resp.get("data"):
        token = resp["data"]["app_access_token"]
        expire = resp["data"].get("expire", 7200)
        _token_cache["token"] = token
        _token_cache["expire_at"] = time.time() + expire
        print(f"[Token] 获取成功，有效期 {expire}s")
        return token
    else:
        print(f"[Token] 获取失败: {json.dumps(resp, ensure_ascii=False)}")
        sys.exit(1)


def send_message(to_user, msg_type="text", content=None, token=None, api_base=None):
    """
    以机器人身份发送消息到单聊

    Args:
        to_user: 接收人的 uuapName（邮箱前缀），多人用 | 分隔
        msg_type: 消息类型 (text/markdown/image/link)
        content: 消息内容
        token: app_access_token（不传则自动获取）
        api_base: API 地址
    """
    if not token:
        app_key, app_secret, api_base_env = get_config()
        api_base = api_base or api_base_env
        token = get_app_access_token(app_key, app_secret, api_base)

    if not api_base:
        api_base = os.environ.get("RULIU_API_BASE", ENVS[DEFAULT_ENV])

    url = f"{api_base}/api/v1/app/message/send"

    # 构建消息体
    payload = {
        "touser": to_user,
        "msgtype": msg_type,
    }

    if msg_type == "text":
        payload["text"] = {"content": content}
    elif msg_type == "markdown":
        payload["markdown"] = {"content": content}
    elif msg_type == "link":
        # content 应为 dict: {"title": "", "description": "", "url": "", "picurl": ""}
        payload["link"] = content if isinstance(content, dict) else {"title": content, "url": ""}
    else:
        payload[msg_type] = {"content": content}

    headers = {
        "Authorization": f"Bearer-{token}",
        "Content-Type": "application/json; charset=utf-8",
        "LOGID": str(int(time.time() * 1000000)),
    }

    print(f"[Send] 发送 {msg_type} 消息给 {to_user} ...")
    resp = http_post(url, payload, headers)

    # API 返回格式可能是 {"code":"ok","data":{"errcode":0,...}} 或直接 {"errcode":0,...}
    data = resp.get("data", resp)
    if data.get("errcode") == 0:
        print(f"[Send] 发送成功! msgkey={data.get('msgkey')}")
        return data
    else:
        print(f"[Send] 发送失败: {json.dumps(resp, ensure_ascii=False)}")
        if data.get("invaliduser"):
            print(f"[Send] 无效用户: {data['invaliduser']}")
        return data


def send_group_message(group_id, msg_type="text", content=None, token=None, api_base=None):
    """
    以机器人身份发送消息到群聊

    Args:
        group_id: 群聊 ID
        msg_type: 消息类型 (text/markdown/image/link)
        content: 消息内容
        token: app_access_token
        api_base: API 地址
    """
    if not token:
        app_key, app_secret, api_base_env = get_config()
        api_base = api_base or api_base_env
        token = get_app_access_token(app_key, app_secret, api_base)

    if not api_base:
        api_base = os.environ.get("RULIU_API_BASE", ENVS[DEFAULT_ENV])

    url = f"{api_base}/api/v1/app/group/message/send"

    payload = {
        "group_id": group_id,
        "msgtype": msg_type,
    }

    if msg_type == "text":
        payload["text"] = {"content": content}
    elif msg_type == "markdown":
        payload["markdown"] = {"content": content}
    else:
        payload[msg_type] = {"content": content}

    headers = {
        "Authorization": f"Bearer-{token}",
        "Content-Type": "application/json; charset=utf-8",
        "LOGID": str(int(time.time() * 1000000)),
    }

    print(f"[Send] 发送 {msg_type} 消息到群 {group_id} ...")
    resp = http_post(url, payload, headers)

    # API 返回格式可能是 {"code":"ok","data":{"errcode":0,...}} 或直接 {"errcode":0,...}
    data = resp.get("data", resp)
    if data.get("errcode") == 0:
        print(f"[Send] 群消息发送成功! msgkey={data.get('msgkey')}")
        return data
    else:
        print(f"[Send] 群消息发送失败: {json.dumps(resp, ensure_ascii=False)}")
        return data


# ========== CLI ==========

def main():
    parser = argparse.ArgumentParser(description="如流机器人消息工具")
    subparsers = parser.add_subparsers(dest="command")

    # token 子命令
    subparsers.add_parser("token", help="获取并显示 app_access_token")

    # send 子命令（单聊）
    send_parser = subparsers.add_parser("send", help="发送单聊消息")
    send_parser.add_argument("--to", required=True, help="接收人 uuapName，多人用|分隔")
    send_parser.add_argument("--text", help="文本消息内容")
    send_parser.add_argument("--markdown", help="Markdown 消息内容")
    send_parser.add_argument("--type", default="text", help="消息类型(默认text)")

    # group 子命令（群聊）
    group_parser = subparsers.add_parser("group", help="发送群聊消息")
    group_parser.add_argument("--id", required=True, help="群聊 ID")
    group_parser.add_argument("--text", help="文本消息内容")
    group_parser.add_argument("--markdown", help="Markdown 消息内容")
    group_parser.add_argument("--type", default="text", help="消息类型(默认text)")

    args = parser.parse_args()

    if args.command == "token":
        token = get_app_access_token()
        print(f"\napp_access_token: {token}")
        print(f"Authorization header: Bearer-{token}")

    elif args.command == "send":
        msg_type = args.type
        content = args.text
        if args.markdown:
            msg_type = "markdown"
            content = args.markdown
        if not content:
            print("错误: 请提供 --text 或 --markdown 参数")
            sys.exit(1)
        send_message(args.to, msg_type=msg_type, content=content)

    elif args.command == "group":
        msg_type = args.type
        content = args.text
        if args.markdown:
            msg_type = "markdown"
            content = args.markdown
        if not content:
            print("错误: 请提供 --text 或 --markdown 参数")
            sys.exit(1)
        send_group_message(args.id, msg_type=msg_type, content=content)

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
