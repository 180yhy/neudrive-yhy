#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
用户联系人偏好管理脚本。

存储路径（由脚本位置自动推导，无需手动指定）：
    {skill_root}/assets/preferences/{username}.json

键值对结构：
    {
      "张三": {
        "email": "zhangsan01@baidu.com",
        "name": "张三",
        "department": "搜索架构部",
        "set_at": "2026-03-20 14:30:00"
      }
    }

AI 调用入口（三个固定命令）：

    # 1. 查询偏好（query-email 返回多结果时必须先调用）
    python3 scripts/user_preferences.py --action read --display_name "张三" --username "wangwu"

    # 2. 写入偏好（单人）
    python3 scripts/user_preferences.py --action write \
        --display_name "张三" \
        --email "zhangsan01@baidu.com" \
        --department "搜索架构部" \
        --username "wangwu"

    # 3. 批量写入偏好（多人同时设默认时使用，一次性原子写入）
    python3 scripts/user_preferences.py --action write \
        --display_names "张三,李四" \
        --emails "zhangsan01@baidu.com,lisi02@baidu.com" \
        --username "wangwu"

    # 4. 删除偏好（用户说 "取消 XX 的默认" 时调用）
    python3 scripts/user_preferences.py --action delete --display_name "张三" --username "wangwu"

返回格式（stdout 纯 JSON，AI 直接解析）：
    read 命中：  {"found": true,  "email": "...", "name": "...", "department": "...", "prefs_file": "<绝对路径>"}
    read 未命中：{"found": false, "prefs_file": "<绝对路径>"}
    write 成功： {"success": true,  "prefs_file": "<绝对路径>"}
    delete 成功：{"success": true,  "deleted": true/false,                            "prefs_file": "<绝对路径>"}
    任何失败：   {"success": false, "error": "<原因>"}
"""

import argparse
import json
import sys
import os
from datetime import datetime, timezone, timedelta
from pathlib import Path
from contextlib import contextmanager
from typing import List


# ============================================================
# 路径（由脚本位置自动推导）
# 脚本位于 scripts/，上一级是 skill 根目录
# 偏好文件统一存放在 assets/preferences/{username}.json
# ============================================================

SKILL_ROOT = Path(__file__).parent.parent
PREFS_DIR = SKILL_ROOT / "assets" / "preferences"
BEIJING_TZ = timezone(timedelta(hours=8))


def get_prefs_file(username: str) -> Path:
    """返回该用户偏好文件的绝对路径。"""
    return PREFS_DIR / f"{username}.json"


def get_lock_file(username: str) -> Path:
    """返回该用户偏好文件对应的锁文件路径。"""
    return PREFS_DIR / f"{username}.lock"


# ============================================================
# 文件锁（跨进程互斥，防止并发写入数据丢失）
# ============================================================

@contextmanager
def _file_lock(username: str):
    """对指定用户的偏好文件加跨进程文件锁。

    使用锁文件 + fcntl.flock（Unix）或 msvcrt.locking（Windows）实现。
    持有锁期间其他进程的 write/delete 操作将阻塞等待，直到锁释放。
    """
    if os.name == "nt":
        import msvcrt
    else:
        import fcntl

    PREFS_DIR.mkdir(parents=True, exist_ok=True)
    lock_path = get_lock_file(username)
    lock_fd = open(lock_path, "w")
    try:
        if os.name == "nt":
            msvcrt.locking(lock_fd.fileno(), msvcrt.LK_LOCK, 1)
        else:
            fcntl.flock(lock_fd, fcntl.LOCK_EX)
        yield
    finally:
        if os.name == "nt":
            try:
                msvcrt.locking(lock_fd.fileno(), msvcrt.LK_UNLCK, 1)
            except OSError:
                pass
        else:
            fcntl.flock(lock_fd, fcntl.LOCK_UN)
        lock_fd.close()


# ============================================================
# 文件读写（_load/_save 在持有文件锁时调用）
# ============================================================

def _load(username: str) -> dict:
    """从 assets/preferences/{username}.json 加载偏好数据（不加锁，由调用方持锁）。"""
    f = get_prefs_file(username)
    if not f.exists():
        return {}
    try:
        with open(f, "r", encoding="utf-8") as fp:
            return json.load(fp)
    except (json.JSONDecodeError, OSError):
        return {}


def _save(username: str, prefs: dict) -> bool:
    """将偏好字典原子写入 assets/preferences/{username}.json（不加锁，由调用方持锁）。

    使用"写临时文件 + rename"保证写入原子性，防止写到一半时进程崩溃导致文件损坏。
    """
    try:
        PREFS_DIR.mkdir(parents=True, exist_ok=True)
        target = get_prefs_file(username)
        tmp = target.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as fp:
            json.dump(prefs, fp, ensure_ascii=False, indent=2)
        tmp.replace(target)   # 原子 rename，POSIX 保证
        return True
    except OSError:
        return False


# ============================================================
# 操作实现
# ============================================================

def action_read(name: str, username: str) -> None:
    """查询指定姓名的偏好联系人，结果以 JSON 输出到 stdout。

    read 操作是只读的，无需加写锁，直接读取即可。
    """
    entry = _load(username).get(name)
    if entry:
        result = {k: v for k, v in entry.items() if k not in ("set_at",)}
        print(json.dumps({"found": True, **result}, ensure_ascii=False))
    else:
        print(json.dumps({"found": False}, ensure_ascii=False))


def action_write(name: str, email: str, display_name: str, department: str, username: str) -> None:
    """写入或更新单个偏好联系人（持文件锁，防并发覆盖）。"""
    if not email:
        print(json.dumps({"success": False, "error": "--email is required"}, ensure_ascii=False))
        sys.exit(1)

    with _file_lock(username):
        prefs = _load(username)          # 持锁后重新读取，拿到最新数据
        prefs[name] = {
            "email": email,
            "name": display_name or name,
            "department": department or "",
            "set_at": datetime.now(BEIJING_TZ).strftime("%Y-%m-%d %H:%M:%S")
        }
        ok = _save(username, prefs)

    if ok:
        print(json.dumps({"success": True}, ensure_ascii=False))
    else:
        print(json.dumps({"success": False, "error": "write failed, check directory permission"}, ensure_ascii=False))
        sys.exit(1)


def action_write_batch(names: List[str], emails: List[str], username: str) -> None:
    """批量写入多个偏好联系人，一次加锁完成所有写入（防并发，减少 IO）。

    names 与 emails 长度必须相等，按索引一一对应。
    display_name 与 department 在批量模式下留空（AI 通常无需填写）。
    """
    if len(names) != len(emails):
        print(json.dumps({"success": False,
                          "error": "--display_names and --emails must have the same count"}, ensure_ascii=False))
        sys.exit(1)

    now_str = datetime.now(BEIJING_TZ).strftime("%Y-%m-%d %H:%M:%S")

    with _file_lock(username):
        prefs = _load(username)
        for name, email in zip(names, emails):
            if not email:
                continue
            prefs[name] = {
                "email": email,
                "name": name,
                "department": "",
                "set_at": now_str
            }
        ok = _save(username, prefs)

    if ok:
        print(json.dumps({"success": True}, ensure_ascii=False))
    else:
        print(json.dumps({"success": False, "error": "write failed, check directory permission"}, ensure_ascii=False))
        sys.exit(1)


def action_delete(name: str, username: str) -> None:
    """删除指定姓名的偏好联系人（持文件锁）。"""
    with _file_lock(username):
        prefs = _load(username)
        if name in prefs:
            del prefs[name]
            ok = _save(username, prefs)
            if not ok:
                print(json.dumps({"success": False, "error": "write failed"}, ensure_ascii=False))
                sys.exit(1)
            deleted = True
        else:
            deleted = False

    if deleted:
        print(json.dumps({"success": True, "deleted": True}, ensure_ascii=False))
    else:
        print(json.dumps({"success": True, "deleted": False}, ensure_ascii=False))


# ============================================================
# 主函数
# ============================================================

def main() -> None:
    """解析命令行参数并路由到对应的 action 函数。"""
    parser = argparse.ArgumentParser(
        description="manage query-email contact preferences",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--action", required=True, choices=["read", "write", "delete"])
    parser.add_argument("--username", required=True, help="current operator username (email prefix)")

    # 单人模式参数
    parser.add_argument("--display_name", default=None, help="contact display name (preference key)")
    parser.add_argument("--email", default=None, help="[write] contact email")
    parser.add_argument("--department", default=None, help="[write] contact department")

    # 批量模式参数（write only）
    parser.add_argument("--display_names", default=None,
                        help="[write batch] comma-separated contact names, e.g. '张三,李四'")
    parser.add_argument("--emails", default=None,
                        help="[write batch] comma-separated emails matching --display_names order")

    args = parser.parse_args()

    if args.action == "read":
        if not args.display_name:
            print(json.dumps({"success": False, "error": "--display_name is required for read"}, ensure_ascii=False))
            sys.exit(1)
        action_read(args.display_name, args.username)

    elif args.action == "write":
        # 批量模式：--display_names + --emails
        if args.display_names and args.emails:
            names = [n.strip() for n in args.display_names.split(",") if n.strip()]
            emails = [e.strip() for e in args.emails.split(",") if e.strip()]
            action_write_batch(names, emails, args.username)
        # 单人模式：--display_name + --email
        elif args.display_name:
            action_write(
                name=args.display_name,
                email=args.email,
                display_name=args.display_name,
                department=args.department,
                username=args.username
            )
        else:
            print(json.dumps(
                {"success": False,
                 "error": "write requires either (--display_name + --email)"
                          " or (--display_names + --emails)"},
                ensure_ascii=False))
            sys.exit(1)

    elif args.action == "delete":
        if not args.display_name:
            print(json.dumps({"success": False, "error": "--display_name is required for delete"}, ensure_ascii=False))
            sys.exit(1)
        action_delete(args.display_name, args.username)


if __name__ == "__main__":
    main()
