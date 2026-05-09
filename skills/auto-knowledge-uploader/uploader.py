#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
自动知识库上传器
支持单文档上传、批量上传、目录管理等功能
"""

import sys
import os
import argparse
import json
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any

# 添加 scripts 目录到路径
scripts_dir = Path(__file__).parent / 'scripts'
sys.path.insert(0, str(scripts_dir))

from knowledge_client import KnowledgeUploader


class UploadHistory:
    """上传历史记录"""
    
    def __init__(self, history_file: str = None):
        """
        初始化历史记录
        
        Args:
            history_file: 历史记录文件路径
        """
        if history_file:
            self.history_file = Path(history_file).expanduser()
        else:
            self.history_file = Path.home() / '.openclaw' / 'skills' / 'auto-knowledge-uploader' / 'history.json'
        
        self.history_file.parent.mkdir(parents=True, exist_ok=True)
        self.history = self._load_history()
    
    def _load_history(self) -> List[Dict[str, Any]]:
        """加载历史记录"""
        if self.history_file.exists():
            try:
                with open(self.history_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                return []
        return []
    
    def _save_history(self):
        """保存历史记录"""
        with open(self.history_file, 'w', encoding='utf-8') as f:
            json.dump(self.history, f, ensure_ascii=False, indent=2)
    
    def add(self, result: Dict[str, Any]):
        """
        添加上传记录
        
        Args:
            result: 上传结果
        """
        record = {
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'success': result['success'],
            'title': result['title'],
            'dir': result['dir'],
            'doc_id': result['doc_id'],
            'doc_url': result['doc_url'],
            'error': result['error']
        }
        
        self.history.insert(0, record)
        self._save_history()
    
    def show(self, limit: int = 10):
        """
        显示历史记录
        
        Args:
            limit: 显示条数
        """
        if not self.history:
            print("📅 暂无上传历史")
            return
        
        print(f"📅 上传历史 (最近{min(limit, len(self.history))}条)")
        print()
        
        for i, record in enumerate(self.history[:limit], 1):
            status = "✅" if record['success'] else "❌"
            print(f"{i}. {status} {record['timestamp']} | {record['title']} | {record['dir']}")
            
            if not record['success']:
                print(f"   ❌ 错误: {record['error']}")
            else:
                print(f"   🔗 {record['doc_url']}")


def load_config() -> Dict[str, Any]:
    """
    加载配置文件
    
    Returns:
        dict: 配置字典
    """
    config_file = Path(__file__).parent / 'scripts' / 'config.yaml'
    
    if config_file.exists():
        try:
            import yaml
            with open(config_file, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        except ImportError:
            print("⚠️  PyYAML 未安装，使用默认配置", file=sys.stderr)
        except Exception as e:
            print(f"⚠️  加载配置文件失败: {str(e)}", file=sys.stderr)
    
    # 默认配置
    return {
        'defaults': {
            'default_parent_dir': '',
            'auto_create_parent': True,
            'history_limit': 50,
            'batch_concurrency': 3,
            'retry_count': 3,
            'request_timeout': 30
        },
        'auth': {
            'use_token': True,
            'token_file': '~/.comate/login',
            'digital_auth': {
                'ak': '',
                'sk': ''
            }
        },
        'logging': {
            'level': 'INFO',
            'file': '~/.openclaw/skills/auto-knowledge-uploader/upload.log',
            'max_size': 10,
            'backup_count': 5
        }
    }


def print_upload_result(result: Dict[str, Any]):
    """
    打印上传结果
    
    Args:
        result: 上传结果
    """
    if result['success']:
        print("✅ 文档上传成功")
        print(f"📄 标题: {result['title']}")
        print(f"📂 目录: {result['dir']}")
        print(f"🔗 链接: {result['doc_url']}")
        print(f"🆔 文档ID: {result['doc_id']}")
    else:
        print("❌ 文档上传失败")
        print(f"📄 标题: {result['title']}")
        print(f"❌ 错误: {result['error']}")


def print_batch_result(results: Dict[str, Any]):
    """
    打印批量上传结果
    
    Args:
        results: 批量上传结果
    """
    print("📦 批量上传完成")
    print(f"✅ 成功: {results['success']} 个文档")
    print(f"❌ 失败: {results['failed']} 个文档")
    print()
    
    if results['success_list']:
        print("成功列表:")
        for i, result in enumerate(results['success_list'], 1):
            print(f"{i}. ✅ {result['title']}")
            print(f"   🔗 {result['doc_url']}")
    
    if results['failed_list']:
        print()
        print("失败列表:")
        for i, result in enumerate(results['failed_list'], 1):
            print(f"{i}. ❌ {result['title']}")
            print(f"   ❌ {result['error']}")


def cmd_upload(args):
    """上传单个文档"""
    config = load_config()
    uploader = KnowledgeUploader(config)
    history = UploadHistory()
    
    # 读取文件内容
    file_path = Path(args.file).expanduser()
    if not file_path.exists():
        print(f"❌ 文件不存在: {file_path}", file=sys.stderr)
        sys.exit(1)
    
    content = file_path.read_text(encoding='utf-8')
    
    if not content.strip():
        print("❌ 文档内容为空", file=sys.stderr)
        sys.exit(1)
    
    # 获取父目录
    parent_dir = args.parent_dir or config['defaults'].get('default_parent_dir', '')
    
    # 上传文档
    result = uploader.upload_document(
        title=args.title,
        content=content,
        parent_dir=parent_dir,
        repo_id=args.repo_id,
        auto_create_parent=config['defaults'].get('auto_create_parent', True)
    )
    
    # 打印结果
    print_upload_result(result)
    
    # 记录历史
    history.add(result)
    
    # 返回状态码
    sys.exit(0 if result['success'] else 1)


def cmd_batch(args):
    """批量上传文档"""
    config = load_config()
    uploader = KnowledgeUploader(config)
    history = UploadHistory()
    
    # 查找所有 Markdown 文件
    directory = Path(args.directory).expanduser()
    if not directory.exists():
        print(f"❌ 目录不存在: {directory}", file=sys.stderr)
        sys.exit(1)
    
    md_files = list(directory.glob('*.md'))
    if not md_files:
        print(f"❌ 目录中没有 Markdown 文件: {directory}", file=sys.stderr)
        sys.exit(1)
    
    # 准备文件列表
    files = []
    for md_file in md_files:
        content = md_file.read_text(encoding='utf-8')
        title = args.prefix + md_file.stem if args.prefix else md_file.stem
        files.append((title, content, args.parent_dir))
    
    # 批量上传
    results = uploader.batch_upload(
        files=files,
        repo_id=args.repo_id,
        auto_create_parent=config['defaults'].get('auto_create_parent', True)
    )
    
    # 打印结果
    print_batch_result(results)
    
    # 记录历史
    for result in results['success_list'] + results['failed_list']:
        history.add(result)
    
    # 返回状态码
    sys.exit(0 if results['failed'] == 0 else 1)


def cmd_create_dir(args):
    """创建目录"""
    config = load_config()
    uploader = KnowledgeUploader(config)
    
    try:
        dir_id = uploader.create_dir(args.dir_name, args.repo_id)
        print(f"✅ 目录创建成功")
        print(f"📁 目录名: {args.dir_name}")
        print(f"🆔 目录ID: {dir_id}")
        sys.exit(0)
    except Exception as e:
        print(f"❌ 创建目录失败: {str(e)}", file=sys.stderr)
        sys.exit(1)


def cmd_list_dirs(args):
    """列出目录"""
    config = load_config()
    uploader = KnowledgeUploader(config)
    
    try:
        repo_id = args.repo_id or uploader.get_personal_repo_id()
        result = uploader.client.query_repo(
            repo_id=repo_id,
            page_num=1,
            page_size=100
        )
        
        if result.get('returnCode') == 200:
            print("📂 目录列表:")
            for doc in result.get('result', {}).get('list', []):
                if doc.get('docType') == 'folder':
                    print(f"  📁 {doc['title']} (ID: {doc['docGuid']})")
        else:
            print(f"❌ 查询失败: {result.get('returnMessage')}", file=sys.stderr)
            sys.exit(1)
    except Exception as e:
        print(f"❌ 列出目录失败: {str(e)}", file=sys.stderr)
        sys.exit(1)


def cmd_history(args):
    """显示上传历史"""
    history = UploadHistory()
    history.show(limit=args.limit)


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description='自动知识库上传器',
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    subparsers = parser.add_subparsers(dest='command', help='子命令')
    
    # 上传命令
    upload_parser = subparsers.add_parser('upload', help='上传单个文档')
    upload_parser.add_argument('title', help='文档标题')
    upload_parser.add_argument('file', help='文档文件路径')
    upload_parser.add_argument('--parent-dir', help='父目录名称')
    upload_parser.add_argument('--repo-id', help='知识库ID')
    upload_parser.set_defaults(func=cmd_upload)
    
    # 批量上传命令
    batch_parser = subparsers.add_parser('batch', help='批量上传文档')
    batch_parser.add_argument('directory', help='目录路径')
    batch_parser.add_argument('--parent-dir', help='父目录名称')
    batch_parser.add_argument('--prefix', help='文档标题前缀')
    batch_parser.add_argument('--repo-id', help='知识库ID')
    batch_parser.set_defaults(func=cmd_batch)
    
    # 创建目录命令
    create_dir_parser = subparsers.add_parser('create-dir', help='创建目录')
    create_dir_parser.add_argument('dir_name', help='目录名称')
    create_dir_parser.add_argument('--repo-id', help='知识库ID')
    create_dir_parser.set_defaults(func=cmd_create_dir)
    
    # 列出目录命令
    list_dirs_parser = subparsers.add_parser('list-dirs', help='列出目录')
    list_dirs_parser.add_argument('--repo-id', help='知识库ID')
    list_dirs_parser.set_defaults(func=cmd_list_dirs)
    
    # 历史记录命令
    history_parser = subparsers.add_parser('history', help='显示上传历史')
    history_parser.add_argument('--limit', type=int, default=10, help='显示条数')
    history_parser.set_defaults(func=cmd_history)
    
    # 解析参数
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(1)
    
    # 执行命令
    args.func(args)


if __name__ == '__main__':
    main()
