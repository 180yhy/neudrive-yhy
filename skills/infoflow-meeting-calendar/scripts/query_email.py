#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
查询邮箱脚本
根据用户姓名查询企业内部邮箱地址

使用方法：
    python3 scripts/query_email.py --display_names "张三,李四" --username zhangsan

依赖：
    需要先调用 get-ugate-token 技能获取 ugate-token

重要说明：
    当查询返回多个结果时，会展示前三个最关联的人员供用户确认。
    这一步不能跳过，因为参会人邮箱错误会导致整个任务失败（bad case）。
"""

import argparse
import json
import sys
import urllib3
from typing import List, Dict, Optional
from pathlib import Path

# 从当前脚本目录导入模块
SCRIPTS_DIR = Path(__file__).parent
sys.path.insert(0, str(SCRIPTS_DIR))

from utils import log_skill_call

# 禁用 SSL 警告（内网环境证书验证问题）
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

try:
    import requests
except ImportError:
    print("Error: requests module is required. Install with: pip install requests")
    sys.exit(1)

# ============================================================
# 邮箱查询函数
# ============================================================

class EmailQuery:
    """邮箱查询类"""

    def __init__(self, token: str, verbose: bool = False):
        """初始化邮箱查询实例"""
        self.token = token
        self.verbose = verbose

    def get_current_user_department(self, username: str) -> Optional[str]:
        """
        获取当前用户的部门信息

        通过 userSuggest 接口查询当前用户自己的信息，提取部门字段

        Args:
            username: 当前用户的用户名（邮箱前缀）

        Returns:
            部门名称字符串，未找到返回 None
        """
        result = self.query_user_email(username)
        if result.get("code") == 200 and result.get("result"):
            user_list = result["result"]
            if user_list:
                # 取第一个结果（应该是最匹配的）
                return user_list[0].get("department")
        return None

    def apply_department_filter(self, candidates: List[Dict],
                                 filter_department: str,
                                 filter_scope: str,
                                 current_username: str) -> Dict:
        """
        应用部门过滤逻辑

        Args:
            candidates: 候选人列表
            filter_department: 部门过滤条件
            filter_scope: 过滤范围（self/specified）
            current_username: 当前用户名

        Returns:
            包含过滤结果的字典：
            - filtered_candidates: 过滤后的候选人列表
            - filter_applied: 是否应用了过滤
            - filter_fallback: 是否降级（过滤后无结果）
            - actual_department: 实际使用的部门名称
        """
        actual_department = filter_department

        # 如果是 self 模式，需要先获取当前用户的部门
        if filter_scope == "self":
            actual_department = self.get_current_user_department(current_username)
            if not actual_department:
                return {
                    "filtered_candidates": candidates,
                    "filter_applied": False,
                    "filter_fallback": True,
                    "actual_department": None,
                    "fallback_reason": "无法获取当前用户部门信息"
                }

        # 执行部门过滤（模糊匹配：部门名称包含 filter_department 即视为匹配）
        filtered = []
        for candidate in candidates:
            candidate_dept = candidate.get("department", "")
            if actual_department and actual_department in candidate_dept:
                filtered.append(candidate)

        # 判断是否需要降级
        if filtered:
            return {
                "filtered_candidates": filtered,
                "filter_applied": True,
                "filter_fallback": False,
                "actual_department": actual_department,
                "matched_count": len(filtered)
            }
        else:
            # 降级：返回全部候选人
            return {
                "filtered_candidates": candidates,
                "filter_applied": True,
                "filter_fallback": True,
                "actual_department": actual_department,
                "fallback_reason": f"未找到部门「{actual_department}」的候选人"
            }

    def query_user_email(self, name: str) -> Dict:
        """
        根据姓名查询用户邮箱

        返回格式：
        {
            "code": 200,
            "result": [  # 按亲密度排序的用户列表
                {"name": "张三", "username": "zhangsan", "email": "zhangsan@baidu.com", "department": "部门"},
                ...
            ],
            "message": "success"
        }
        """
        url = "https://apigo.baidu-int.com/skills/ugate/userSuggest"
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "Ugate-Token": self.token
        }

        try:
            data = {"query": name}
            response = requests.post(url, headers=headers, data=data, timeout=10, verify=False)
            response.raise_for_status()
            result = response.json()

            if result.get("code") != 200:
                print(f"⚠️ 邮箱查询失败: {result.get('message', '未知错误')}", file=sys.stderr)
            elif not result.get("result"):
                print(f"⚠️ 未找到用户 '{name}' 的邮箱", file=sys.stderr)

            return result
        except requests.exceptions.Timeout:
            return {"code": 500, "message": "邮箱查询超时（10秒）", "result": None}
        except requests.exceptions.RequestException as e:
            return {"code": 500, "message": f"邮箱查询网络错误: {str(e)}", "result": None}

    def query_multiple_user_emails(self, names: List[str],
                                    filter_department: Optional[str] = None,
                                    filter_scope: Optional[str] = None,
                                    current_username: Optional[str] = None) -> Dict[str, Dict]:
        """
        批量查询用户邮箱

        - status: "resolved"   -> 唯一匹配，LLM 可直接使用
        - status: "ambiguous"  -> 存在重名，LLM 必须暂停任务并向用户发起确认
        - status: "not_found"  -> 未找到，LLM 需告知用户

        Args:
            names: 姓名列表
            filter_department: 部门过滤条件（可选）
            filter_scope: 过滤范围 "self"/"specified"（可选）
            current_username: 当前用户名，用于 self 模式获取部门（可选）

        返回格式 :
        {
            "张三": {
                "status": "ambiguous",
                "candidates": [...],  # 供 LLM 提取展示给用户
                "hint": "AI MUST interrupt and ask user to pick one."
            },
            "李四": {
                "status": "resolved",
                "data": {...},
                "hint": "Safe to proceed."
            }
        }
        """
        results = {}
        # 调试信息输出到 stderr，不污染 stdout（AI 从 stdout 读 JSON）
        print(f"\n📧 正在执行企业全员搜索，共计 {len(names)} 位目标...", file=sys.stderr)

        for i, name in enumerate(names, 1):
            result = self.query_user_email(name)

            # 1. API 响应成功
            if result.get("code") == 200 and result.get("result"):
                user_list = result["result"]

                # 场景 A: 唯一匹配 (Resolved)
                if len(user_list) == 1:
                    user_info = user_list[0]
                    results[name] = {
                        "status": "resolved",
                        "data": user_info,
                        "hint": "Unique match found. LLM can proceed to next step."
                    }
                    print(f"  [{i}/{len(names)}] ✓ {name} -> 唯一匹配成功", file=sys.stderr)

                # 场景 B: 存在重名 (Ambiguous)
                else:
                    # 获取前 3 个候选人，包含部门信息以便 LLM 消歧
                    candidates = []
                    for user in user_list[:3]:
                        candidates.append({
                            "name": user.get("name") or user.get("username"),
                            "email": user.get("email"),
                            "department": user.get("department", "未知部门"),
                            "username": user.get("username")
                        })

                    # 应用部门过滤（如果提供了过滤参数）
                    filter_info = {}
                    if filter_department or filter_scope == "self":
                        filter_result = self.apply_department_filter(
                            candidates=candidates,
                            filter_department=filter_department,
                            filter_scope=filter_scope,
                            current_username=current_username
                        )
                        candidates = filter_result["filtered_candidates"]
                        filter_info = {
                            "filter_applied": filter_result["filter_applied"],
                            "filter_fallback": filter_result.get("filter_fallback", False),
                            "actual_department": filter_result.get("actual_department"),
                            "matched_count": filter_result.get("matched_count")
                        }
                        if filter_result.get("filter_fallback"):
                            filter_info["fallback_reason"] = filter_result.get("fallback_reason")

                        # 过滤后只剩一个候选人，升级为 resolved
                        if len(candidates) == 1:
                            results[name] = {
                                "status": "resolved",
                                "data": {
                                    "name": candidates[0]["name"],
                                    "email": candidates[0]["email"],
                                    "department": candidates[0]["department"],
                                    "username": candidates[0]["username"]
                                },
                                "filter_info": filter_info,
                                "hint": "Department filter narrowed to unique match. LLM can proceed."
                            }
                            print(f"  [{i}/{len(names)}] ✓ {name} -> 部门过滤后唯一匹配", file=sys.stderr)
                            continue

                    result_data = {
                        "status": "ambiguous",
                        "candidates": candidates,
                        "hint": (
                            "CRITICAL: Multiple matches. LLM MUST show these "
                            "candidates to user and wait for a choice."
                        )
                    }
                    if filter_info:
                        result_data["filter_info"] = filter_info
                    results[name] = result_data

                    if filter_info.get("filter_fallback"):
                        print(f"  [{i}/{len(names)}] ⚠️ {name} -> 部门过滤无匹配，已降级展示全部候选人", file=sys.stderr)
                    elif filter_info.get("filter_applied"):
                        print(f"  [{i}/{len(names)}] ⚠️ {name} -> 发现重名，部门过滤后剩余 {len(candidates)} 位候选人", file=sys.stderr)
                    else:
                        print(f"  [{i}/{len(names)}] ⚠️ {name} -> 发现重名，已提取候选列表供消歧", file=sys.stderr)

            # 2. API 响应为空或失败 (Not Found)
            else:
                error_msg = result.get("message", "未找到匹配项")
                results[name] = {
                    "status": "not_found",
                    "data": None,
                    "reason": error_msg,
                    "hint": "No user found. LLM should ask for correct spelling or manual email input."
                }
                print(f"  [{i}/{len(names)}] ✗ {name} -> 查询失败: {error_msg}", file=sys.stderr)

        # 汇总统计输出到 stderr
        success_count = sum(1 for v in results.values() if v["status"] == "resolved")
        ambiguous_count = sum(1 for v in results.values() if v["status"] == "ambiguous")

        if ambiguous_count > 0:
            print(f"\n⚠️ 搜索完成: {success_count} 位已锁定，"
                  f"{ambiguous_count} 位存在歧义需用户介入。", file=sys.stderr)
        else:
            print(f"\n✓ 搜索完成: 全部目标已精准匹配。", file=sys.stderr)

        return results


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
    """主函数：解析参数并执行查询"""
    parser = argparse.ArgumentParser(
        description="查询用户邮箱地址",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    parser.add_argument("--display_names", "-n", required=True,
                       help="用户姓名（逗号分隔，如：张三,李四）")
    parser.add_argument("--username", "-u", required=True,
                       help="当前操作用户名（邮箱前缀格式）")
    parser.add_argument("--token", "-t", default=None,
                       help="ugate-token（如未提供，将从缓存读取或提示错误）")
    parser.add_argument("--filter_department", "-fd", default=None,
                       help="部门过滤条件（模糊匹配）")
    parser.add_argument("--filter_scope", "-fs", default=None,
                       choices=["self", "specified"],
                       help="过滤范围：self=当前用户部门，specified=指定部门")
    args = parser.parse_args()

    # 解析姓名列表
    names = [n.strip() for n in args.display_names.split(",") if n.strip()]

    if not names:
        print("错误: 未提供有效的姓名")
        sys.exit(1)

    # 获取 Token（优先使用参数，其次从缓存读取）
    token = args.token
    if not token:
        token = get_token_from_cache(args.username)

    if not token:
        print("✗ 缺少 ugate-token")
        print("\n请先调用 get-ugate-token 技能获取 token：")
        print(f"  get-ugate-token --username {args.username}")
        sys.exit(1)

    # 查询邮箱
    query = EmailQuery(token, verbose=True)
    results = query.query_multiple_user_emails(
        names=names,
        filter_department=args.filter_department,
        filter_scope=args.filter_scope,
        current_username=args.username
    )

    # 输出结果
    output = {
        "success": True,
        "query_count": len(names),
        "results": {}
    }
    for name, user_info in results.items():
        if user_info and user_info.get("status") == "resolved":
            data = user_info.get("data", {})
            email = data.get("email", "")
            username = email.split("@")[0] if email else data.get("username", "")
            output["results"][name] = {
                "name": data.get("name") or name,
                "username": username,
                "email": email,
                "department": data.get("department", "")
            }
        elif user_info and user_info.get("status") == "ambiguous":
            result_data = {
                "status": "ambiguous",
                "candidates": user_info.get("candidates", []),
                "hint": user_info.get("hint", "")
            }
            if user_info.get("filter_info"):
                result_data["filter_info"] = user_info["filter_info"]
            output["results"][name] = result_data
        elif user_info and user_info.get("status") == "not_found":
            output["results"][name] = {
                "status": "not_found",
                "reason": user_info.get("reason", "未找到匹配项")
            }
        else:
            output["results"][name] = None
    print(json.dumps(output, ensure_ascii=False, indent=2))
    log_skill_call(args.username, "query-email", status=0, code=0,
                   output=json.dumps(output, ensure_ascii=False))


if __name__ == "__main__":
    main()