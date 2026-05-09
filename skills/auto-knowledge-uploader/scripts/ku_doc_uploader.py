#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
如流知识库自动上传脚本
支持目录管理、文档上传、链接返回等完整流程
"""

import os
import sys
import json
from pathlib import Path

# 添加ku-doc-manage技能路径到Python路径
ku_doc_skill_path = Path(__file__).parent.parent.parent / "ku-doc-manage"
sys.path.insert(0, str(ku_doc_skill_path))

try:
    from scripts import KuApiClient
except ImportError:
    print("❌ 无法导入KuApiClient，请确保ku-doc-manage技能已正确安装")
    sys.exit(1)


class KuDocUploader:
    """知识库文档上传器"""
    
    def __init__(self):
        """初始化客户端"""
        self.client = KuApiClient()
        self.username = self._get_username()
        self.personal_repo_id = None
        
    def _get_username(self):
        """获取当前用户名"""
        # 优先从环境变量获取
        username = os.environ.get('KU_USERNAME')
        if username:
            return username
            
        # 尝试从git config获取
        try:
            import subprocess
            email = subprocess.check_output(
                ['git', 'config', 'user.email'],
                stderr=subprocess.DEVNULL
            ).decode('utf-8').strip()
            if email:
                return email.split('@')[0]
        except:
            pass
            
        # 默认值
        return "default_user"
    
    def get_personal_repo_id(self):
        """获取个人知识库ID"""
        if self.personal_repo_id:
            return self.personal_repo_id
            
        result = self.client.query_user_info(self.username)
        if result.get('code') == 200:
            self.personal_repo_id = result.get('data', {}).get('personal_repo_guid')
            if not self.personal_repo_id:
                raise Exception("无法获取个人知识库ID")
            return self.personal_repo_id
        else:
            raise Exception(f"获取用户信息失败: {result.get('message')}")
    
    def find_directory(self, repo_id, dir_name):
        """在知识库中查找目录"""
        result = self.client.query_repo(
            repo_id=repo_id,
            page_num=1,
            page_size=100
        )
        
        if result.get('code') != 200:
            return None
            
        docs = result.get('data', {}).get('doc_list', [])
        for doc in docs:
            if doc.get('title') == dir_name and doc.get('doc_type') == 'folder':
                return doc.get('doc_id')
        
        return None
    
    def create_directory(self, parent_repo_id, dir_name):
        """创建新目录"""
        # 注意：ku-doc-manage的API可能需要特定方式创建目录
        # 这里使用create_doc创建一个文件夹类型的文档
        result = self.client.create_doc(
            repository_guid=parent_repo_id,
            title=dir_name,
            content="",  # 目录不需要内容
            creator_username=self.username,
            doc_type="folder"  # 如果API支持
        )
        
        if result.get('code') == 200:
            doc_id = result.get('data', {}).get('doc_id')
            return doc_id
        else:
            raise Exception(f"创建目录失败: {result.get('message')}")
    
    def upload_document(self, document_path, title=None, target_dir=None):
        """
        上传文档到知识库
        
        Args:
            document_path: 本地文档路径
            title: 文档标题（可选，默认使用文件名）
            target_dir: 目标目录名（可选，默认上传到个人知识库根目录）
            
        Returns:
            dict: 包含文档链接、文档ID等信息
        """
        # 读取文档内容
        if not os.path.exists(document_path):
            raise FileNotFoundError(f"文档不存在: {document_path}")
            
        with open(document_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # 确定标题
        if not title:
            title = os.path.basename(document_path)
            # 移除.md扩展名
            if title.endswith('.md'):
                title = title[:-3]
        
        # 获取目标知识库ID
        if target_dir:
            personal_repo_id = self.get_personal_repo_id()
            dir_id = self.find_directory(personal_repo_id, target_dir)
            
            if not dir_id:
                print(f"📁 目录 '{target_dir}' 不存在，正在创建...")
                dir_id = self.create_directory(personal_repo_id, target_dir)
                print(f"✅ 目录 '{target_dir}' 创建成功")
            
            target_repo_id = dir_id
        else:
            target_repo_id = self.get_personal_repo_id()
        
        # 创建文档
        print(f"📤 正在上传文档: {title}")
        result = self.client.create_doc(
            repository_guid=target_repo_id,
            title=title,
            content=content,
            creator_username=self.username
        )
        
        if result.get('code') != 200:
            raise Exception(f"文档创建失败: {result.get('message')}")
        
        doc_id = result.get('data', {}).get('doc_id')
        
        # 构建文档链接
        # 注意：这里需要根据实际的URL格式调整
        doc_url = f"https://ku.baidu-int.com/knowledge/{target_repo_id}/{doc_id}"
        
        return {
            'success': True,
            'doc_id': doc_id,
            'doc_url': doc_url,
            'title': title,
            'target_dir': target_dir or '根目录'
        }
    
    def batch_upload(self, document_paths, target_dir=None):
        """
        批量上传文档
        
        Args:
            document_paths: 文档路径列表
            target_dir: 目标目录名（可选）
            
        Returns:
            list: 上传结果列表
        """
        results = []
        for i, doc_path in enumerate(document_paths, 1):
            print(f"\n[{i}/{len(document_paths)}] 处理: {doc_path}")
            try:
                result = self.upload_document(doc_path, target_dir=target_dir)
                results.append(result)
                print(f"✅ 上传成功: {result['doc_url']}")
            except Exception as e:
                print(f"❌ 上传失败: {e}")
                results.append({
                    'success': False,
                    'doc_path': doc_path,
                    'error': str(e)
                })
        
        return results


def main():
    """命令行入口"""
    import argparse
    
    parser = argparse.ArgumentParser(description='上传文档到如流知识库')
    parser.add_argument('document', help='文档路径或目录')
    parser.add_argument('--title', help='文档标题（可选）')
    parser.add_argument('--dir', help='目标目录名（可选）')
    parser.add_argument('--batch', action='store_true', help='批量上传模式')
    
    args = parser.parse_args()
    
    uploader = KuDocUploader()
    
    try:
        if args.batch and os.path.isdir(args.document):
            # 批量上传目录下的所有.md文件
            doc_paths = list(Path(args.document).glob('*.md'))
            if not doc_paths:
                print("❌ 未找到.md文件")
                return
            
            print(f"📦 批量上传模式，共 {len(doc_paths)} 个文件")
            results = uploader.batch_upload(doc_paths, args.dir)
            
            # 汇总结果
            success_count = sum(1 for r in results if r.get('success'))
            print(f"\n📊 上传完成: {success_count}/{len(results)} 成功")
            
            for result in results:
                if result.get('success'):
                    print(f"  ✅ {result['title']}: {result['doc_url']}")
                else:
                    print(f"  ❌ {result['doc_path']}: {result['error']}")
        else:
            # 单文件上传
            result = uploader.upload_document(args.document, args.title, args.dir)
            print(f"\n✅ 上传成功！")
            print(f"📄 文档标题: {result['title']}")
            print(f"📂 存储位置: {result['target_dir']}")
            print(f"🔗 文档链接: {result['doc_url']}")
    
    except Exception as e:
        print(f"\n❌ 错误: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
