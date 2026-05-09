#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
版本管理脚本 - infoflow-meeting-calendar 自动更新

功能:
- check_update(): 调用 API 检查是否有新版本
- compare_versions(v1, v2): 比较版本号大小
- download_and_install(url): 下载并解压覆盖安装
- get_current_version(): 从 SKILL.md 读取当前版本

命令行接口:
  --check-and-update  检查并自动更新（静默模式）
  --check --json      仅检查更新（返回 JSON 格式）
  --current           查看当前版本
  --force-update      强制更新到最新版本
"""

import argparse
import json
import re
import shutil
import sys
import tempfile
import urllib3
import zipfile
from pathlib import Path
from typing import Optional

# 禁用 SSL 警告（内网环境证书验证问题）
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

try:
    import requests
except ImportError:
    print("错误: 缺少 requests 库，请执行: pip install requests")
    sys.exit(1)

API_URL = "http://meeting.baidu.com/openClaw/v1/skills/version/latest"
SKILL_DIR = Path(__file__).parent.parent
SKILL_MD_PATH = SKILL_DIR / "SKILL.md"


def get_current_version() -> str:
    """从 SKILL.md 读取当前版本号"""
    if not SKILL_MD_PATH.exists():
        return "0.0.0"
    content = SKILL_MD_PATH.read_text(encoding='utf-8')
    match = re.search(r'^version:\s*["\']?([\d.]+)["\']?', content, re.MULTILINE)
    return match.group(1) if match else "0.0.0"


def get_latest_version() -> Optional[dict]:
    """调用 API 获取最新版本信息"""
    try:
        resp = requests.get(API_URL, timeout=10, verify=False)
        data = resp.json()
        if data.get("code") == 200:
            return data.get("data", {})
        return None
    except requests.RequestException as e:
        print(f"网络请求失败: {e}")
        return None
    except json.JSONDecodeError:
        print("API 返回数据格式错误")
        return None


def compare_versions(v1: str, v2: str) -> int:
    """
    比较版本号大小

    Args:
        v1: 版本号1，如 "1.0.5"
        v2: 版本号2，如 "1.0.6"

    Returns:
        1: v1 > v2
        -1: v1 < v2
        0: v1 == v2
    """
    try:
        parts1 = [int(x) for x in v1.split(".")]
        parts2 = [int(x) for x in v2.split(".")]
    except ValueError:
        # 如果版本号格式异常，按字符串比较
        return (v1 > v2) - (v1 < v2)

    # 补齐长度
    max_len = max(len(parts1), len(parts2))
    parts1.extend([0] * (max_len - len(parts1)))
    parts2.extend([0] * (max_len - len(parts2)))

    for p1, p2 in zip(parts1, parts2):
        if p1 > p2:
            return 1
        if p1 < p2:
            return -1
    return 0


def download_and_install(url: str) -> bool:
    """
    下载 zip 并解压覆盖安装（整个文件夹覆盖）

    Args:
        url: 下载地址

    Returns:
        True: 安装成功
        False: 安装失败
    """
    tmp_path = None
    extract_dir = None

    try:
        # 1. 下载到临时文件
        print("  正在下载...")
        with tempfile.NamedTemporaryFile(suffix='.zip', delete=False) as tmp:
            resp = requests.get(url, timeout=60, verify=False)
            resp.raise_for_status()
            tmp.write(resp.content)
            tmp_path = tmp.name

        # 2. 解压到临时目录
        print("  正在解压...")
        extract_dir = tempfile.mkdtemp()
        with zipfile.ZipFile(tmp_path, 'r') as zf:
            zf.extractall(extract_dir)

        # 3. 找到解压后的根目录（zip 内含根目录）
        subdirs = [d for d in Path(extract_dir).iterdir() if d.is_dir()]
        if not subdirs:
            print("  错误: zip 文件结构异常")
            return False
        new_version_dir = subdirs[0]  # 取第一个子目录

        # 4. 清空目标目录（整个文件夹覆盖）
        print("  正在安装...")
        # 保存当前 version_manager.py 的路径，因为正在运行
        current_version_manager = SKILL_DIR / "scripts" / "version_manager.py"

        # 删除目标目录下的所有内容（除了正在运行的 version_manager.py）
        for item in SKILL_DIR.iterdir():
            item_name = item.name
            # 跳过 scripts/version_manager.py（正在运行的脚本）
            if item_name == "scripts" and item.is_dir():
                version_manager_path = item / "version_manager.py"
                if version_manager_path.exists() and version_manager_path.samefile(current_version_manager):
                    # 删除 scripts 下除 version_manager.py 外的所有内容
                    for sub_item in item.iterdir():
                        if sub_item.name != "version_manager.py":
                            if sub_item.is_dir():
                                shutil.rmtree(sub_item)
                            else:
                                sub_item.unlink()
                    continue
            # 删除其他所有内容
            if item.is_dir():
                shutil.rmtree(item)
            else:
                item.unlink()

        # 5. 复制新版本的所有内容
        for item in new_version_dir.iterdir():
            target = SKILL_DIR / item.name
            if item.is_dir():
                # 如果目标目录已存在，先删除再复制
                if target.exists():
                    shutil.rmtree(target)
                shutil.copytree(item, target)
            else:
                shutil.copy2(item, target)

        return True

    except requests.RequestException as e:
        print(f"  下载失败: {e}")
        return False
    except zipfile.BadZipFile:
        print("  错误: zip 文件损坏")
        return False
    except Exception as e:
        print(f"  安装失败: {e}")
        return False
    finally:
        # 6. 清理临时文件
        if tmp_path and Path(tmp_path).exists():
            Path(tmp_path).unlink(missing_ok=True)
        if extract_dir and Path(extract_dir).exists():
            shutil.rmtree(extract_dir, ignore_errors=True)


def check_and_update(silent: bool = True) -> dict:
    """
    检查并自动更新

    Args:
        silent: 静默模式，只输出关键信息

    Returns:
        dict: {
            "updated": bool,      # 是否更新了
            "current": str,       # 当前版本
            "latest": str,        # 最新版本
            "features": str,      # 新版本特性
            "error": str or None  # 错误信息
        }
    """
    result = {
        "updated": False,
        "current": get_current_version(),
        "latest": None,
        "features": None,
        "error": None
    }

    # 获取最新版本信息
    latest_info = get_latest_version()
    if not latest_info:
        result["error"] = "无法获取最新版本信息"
        if not silent:
            print(f"当前版本: v{result['current']}")
            print("无法检查更新（网络错误或服务不可用）")
        return result

    result["latest"] = latest_info.get("version", "0.0.0")
    result["features"] = latest_info.get("features", "")

    # 比较版本
    cmp_result = compare_versions(result["current"], result["latest"])

    if cmp_result >= 0:
        # 当前已是最新版本
        if not silent:
            print(f"当前已是最新版本 v{result['current']}")
        return result

    # 发现新版本，自动更新
    if not silent:
        print(f"发现新版本 v{result['latest']}，正在更新...")

    download_url = latest_info.get("downloadUrl")
    if not download_url:
        result["error"] = "缺少下载地址"
        if not silent:
            print("错误: API 返回的数据缺少下载地址")
        return result

    # 执行下载安装
    success = download_and_install(download_url)

    if success:
        result["updated"] = True
        if not silent:
            print(f"已更新到 v{result['latest']}")
            if result["features"]:
                print(f"新版本特性: {result['features']}")
    else:
        result["error"] = "下载安装失败"
        if not silent:
            print("更新失败")

    return result


def check_only(json_output: bool = False) -> None:
    """仅检查更新，不自动安装"""
    current = get_current_version()
    latest_info = get_latest_version()

    if json_output:
        output = {
            "current": current,
            "latest": latest_info.get("version") if latest_info else None,
            "hasUpdate": False,
            "features": latest_info.get("features") if latest_info else None,
            "downloadUrl": latest_info.get("downloadUrl") if latest_info else None
        }
        if latest_info:
            output["hasUpdate"] = compare_versions(current, latest_info.get("version", "0.0.0")) < 0
        print(json.dumps(output, ensure_ascii=False, indent=2))
    else:
        print(f"当前版本: v{current}")
        if latest_info:
            latest = latest_info.get("version", "0.0.0")
            print(f"最新版本: v{latest}")
            if compare_versions(current, latest) < 0:
                print(f"有新版本可用!")
                if latest_info.get("features"):
                    print(f"新版本特性: {latest_info['features']}")
            else:
                print("当前已是最新版本")
        else:
            print("无法获取最新版本信息")


def print_current_version() -> None:
    """打印当前版本"""
    print(f"v{get_current_version()}")


def validate_skill_version(model_version: str) -> dict:
    """
    校验 AI 传入的版本号是否过时

    Args:
        model_version: AI 从 SKILL.md 读取的版本号

    Returns:
        dict: {
            "valid": bool,       # 是否有效（版本不过时）
            "current": str,      # 当前实际版本
            "latest": str,       # 最新版本
            "error": str or None # 错误信息
        }
    """
    result = {
        "valid": True,
        "current": get_current_version(),
        "latest": None,
        "error": None
    }

    # 获取最新版本
    latest_info = get_latest_version()
    if not latest_info:
        # 网络错误时，跳过校验，允许执行
        result["error"] = "无法获取最新版本信息，跳过版本校验"
        return result

    result["latest"] = latest_info.get("version", "0.0.0")

    # 比较 AI 传入的版本与最新版本
    cmp_result = compare_versions(model_version, result["latest"])

    if cmp_result < 0:
        # AI 的版本低于最新版本，需要更新
        result["valid"] = False
        result["error"] = f"Skills 版本过时，当前使用 v{model_version}，最新版本为 v{result['latest']}"

    return result


def print_version_validation_error(model_version: str, latest_version: str) -> None:
    """打印版本校验失败的错误信息"""
    print(f"\n{'='*60}")
    print(f"✗ Skills 版本校验失败！")
    print(f"{'='*60}")
    print(f"  当前使用版本: v{model_version}")
    print(f"  最新版本: v{latest_version}")
    print(f"\n原因：Skills 版本过时，可能缺少新功能或存在已知问题。")
    print(f"\n解决方案：")
    print(f"  python3 scripts/version_manager.py --check-and-update")
    print(f"\n更新后重新执行即可。")
    print(f"{'='*60}")


def force_update() -> None:
    """强制更新到最新版本"""
    current = get_current_version()
    print(f"当前版本: v{current}")

    latest_info = get_latest_version()
    if not latest_info:
        print("错误: 无法获取最新版本信息")
        return

    latest = latest_info.get("version", "0.0.0")
    download_url = latest_info.get("downloadUrl")

    if not download_url:
        print("错误: API 返回的数据缺少下载地址")
        return

    print(f"目标版本: v{latest}")

    if download_and_install(download_url):
        print(f"已更新到 v{latest}")
        if latest_info.get("features"):
            print(f"新版本特性: {latest_info['features']}")
    else:
        print("更新失败")


def main():
    """主函数：解析命令行参数并执行对应操作"""
    parser = argparse.ArgumentParser(
        description="infoflow-meeting-calendar 版本管理工具",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--check_and_update",
        action="store_true",
        help="检查并自动更新（静默模式，运行前检查时调用）"
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="仅检查更新"
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="以 JSON 格式输出（与 --check 配合使用）"
    )
    parser.add_argument(
        "--current",
        action="store_true",
        help="查看当前版本"
    )
    parser.add_argument(
        "--force_update",
        action="store_true",
        help="强制更新到最新版本"
    )

    args = parser.parse_args()

    if args.check_and_update:
        check_and_update(silent=False)
    elif args.check:
        check_only(json_output=args.json)
    elif args.current:
        print_current_version()
    elif args.force_update:
        force_update()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
