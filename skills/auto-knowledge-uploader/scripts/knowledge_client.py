#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
知识库客户端
基于 ku-doc-manage skill 的 API 客户端进行封装
"""

import sys
import os
from pathlib import Path
from typing import Optional, Dict, Any, List
import json
import time

# 添加 ku-doc-manage 的 scripts 目录到路径
ku_doc_scripts = Path(__file__).parent.parent.parent / 'ku-doc-manage' / 'scripts'
if ku_doc_scripts.exists():
    sys.path.insert(0, str(ku_doc_scripts))
    try:
        from ku_api_client import KuApiClient
        KU_API_AVAILABLE = True
    except ImportError:
        KU_API_AVAILABLE = False
else:
    KU_API_AVAILABLE = False


class KnowledgeUploader:
    """知识库上传器"""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        初始化上传器
        
        Args:
            config: 配置字典
        """
        self.config = config or {}
        self.client = None
        self.username = self._get_username()
        self.repo_id = None
        self._init_client()
    
    def _get_username(self) -> str:
        """
        获取用户名
        优先级: 环境变量 > git config > 默认值
        
        Returns:
            str: 用户名
        """
        # 尝试从环境变量获取
        username = os.environ.get('KU_USERNAME')
        if username:
            return username
        
        # 尝试从 git config 获取
        try:
            import subprocess
            email = subprocess.check_output(
                ['git', 'config', 'user.email'],
                stderr=subprocess.DEVNULL
            ).decode().strip()
            if email and '@' in email:
                return email.split('@')[0]
        except:
            pass
        
        # 默认值
        return os.environ.get('KU_DEFAULT_USERNAME', 'hantao06')
    
    def _init_client(self):
        """初始化 API 客户端"""
        if not KU_API_AVAILABLE:
            raise RuntimeError("ku-doc-manage skill 不可用，请先安装")
        
        try:
            self.client = KuApiClient()
        except Exception as e:
            raise RuntimeError(f"初始化客户端失败: {str(e)}")
    
    def get_personal_repo_id(self) -> str:
        """
        获取个人知识库 ID
        
        Returns:
            str: 知识库 ID
        """
        if self.repo_id:
            return self.repo_id
        
        # 从环境变量获取
        repo_id = os.environ.get('DEFAULT_REPO_ID')
        if repo_id:
            self.repo_id = repo_id
            return repo_id
        
        # 从 API 获取
        try:
            user_info = self.client.query_user_info(username=self.username)
            if user_info.get('returnCode') == 200:
                self.repo_id = user_info['result']['userPersonalRepo']['repositoryGuid']
                return self.repo_id
            else:
                raise RuntimeError(f"获取用户信息失败: {user_info.get('returnMessage')}")
        except Exception as e:
            raise RuntimeError(f"获取个人知识库 ID 失败: {str(e)}")
    
    def find_dir_by_name(self, dir_name: str, repo_id: Optional[str] = None) -> Optional[str]:
        """
        根据目录名称查找目录 ID
        
        Args:
            dir_name: 目录名称
            repo_id: 知识库 ID，不指定则使用个人知识库
            
        Returns:
            str: 目录 ID，如果不存在则返回 None
        """
        if not repo_id:
            repo_id = self.get_personal_repo_id()
        
        try:
            # 查询文档列表
            result = self.client.query_repo(
                repo_id=repo_id,
                page_num=1,
                page_size=100
            )
            
            if result.get('returnCode') != 200:
                return None
            
            # 查找匹配的目录
            for doc in result.get('result', {}).get('list', []):
                if doc.get('title') == dir_name and doc.get('docType') == 'folder':
                    return doc.get('docGuid')
            
            return None
            
        except Exception as e:
            print(f"⚠️  查找目录失败: {str(e)}", file=sys.stderr)
            return None
    
    def create_dir(self, dir_name: str, repo_id: Optional[str] = None) -> str:
        """
        创建目录
        
        Args:
            dir_name: 目录名称
            repo_id: 知识库 ID，不指定则使用个人知识库
            
        Returns:
            str: 目录 ID
        """
        if not repo_id:
            repo_id = self.get_personal_repo_id()
        
        try:
            result = self.client.create_doc(
                repository_guid=repo_id,
                creator_username=self.username,
                title=dir_name,
                content="",  # 目录内容为空
                create_mode=1  # 创建目录
            )
            
            if result.get('returnCode') == 200:
                return result['result']['docGuid']
            else:
                raise RuntimeError(f"创建目录失败: {result.get('returnMessage')}")
                
        except Exception as e:
            raise RuntimeError(f"创建目录异常: {str(e)}")
    
    def upload_document(
        self,
        title: str,
        content: str,
        parent_dir: Optional[str] = None,
        repo_id: Optional[str] = None,
        auto_create_parent: bool = True
    ) -> Dict[str, Any]:
        """
        上传文档到知识库
        
        Args:
            title: 文档标题
            content: 文档内容
            parent_dir: 父目录名称
            repo_id: 知识库 ID
            auto_create_parent: 是否自动创建父目录
            
        Returns:
            dict: 上传结果
        """
        result = {
            'success': False,
            'title': title,
            'dir': parent_dir or '根目录',
            'doc_id': '',
            'doc_url': '',
            'error': ''
        }
        
        try:
            # 获取知识库 ID
            if not repo_id:
                repo_id = self.get_personal_repo_id()
            
            # 获取父目录 ID
            parent_doc_guid = None
            if parent_dir:
                parent_doc_guid = self.find_dir_by_name(parent_dir, repo_id)
                
                # 如果目录不存在且允许自动创建
                if not parent_doc_guid and auto_create_parent:
                    print(f"📁 自动创建目录: {parent_dir}")
                    parent_doc_guid = self.create_dir(parent_dir, repo_id)
                    result['dir'] = parent_dir
            
            # 上传文档
            create_result = self.client.create_doc(
                repository_guid=repo_id,
                creator_username=self.username,
                title=title,
                content=content,
                parent_doc_guid=parent_doc_guid,
                create_mode=2  # 指定文档内容创建
            )
            
            if create_result.get('returnCode') == 200:
                doc_info = create_result['result']
                result['success'] = True
                result['doc_id'] = doc_info.get('docGuid', '')
                result['doc_url'] = doc_info.get('url', '')
            else:
                result['error'] = create_result.get('returnMessage', '未知错误')
            
            return result
            
        except Exception as e:
            result['error'] = str(e)
            return result
    
    def batch_upload(
        self,
        files: List[tuple],
        repo_id: Optional[str] = None,
        auto_create_parent: bool = True
    ) -> Dict[str, Any]:
        """
        批量上传文档
        
        Args:
            files: 文件列表，每个元素为 (title, content, parent_dir)
            repo_id: 知识库 ID
            auto_create_parent: 是否自动创建父目录
            
        Returns:
            dict: 批量上传结果
        """
        results = {
            'total': len(files),
            'success': 0,
            'failed': 0,
            'success_list': [],
            'failed_list': []
        }
        
        for title, content, parent_dir in files:
            result = self.upload_document(
                title=title,
                content=content,
                parent_dir=parent_dir,
                repo_id=repo_id,
                auto_create_parent=auto_create_parent
            )
            
            if result['success']:
                results['success'] += 1
                results['success_list'].append(result)
            else:
                results['failed'] += 1
                results['failed_list'].append(result)
        
        return results
