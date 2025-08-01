#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
utrack API操作类
"""

import requests
import logging
from typing import Dict, List, Optional, Tuple
from config import UTRACK_API_KEY, UTRACK_BASE_URL

logger = logging.getLogger(__name__)

class UTrackAPI:
    """utrack API操作类"""
    
    def __init__(self, api_key: str = None):
        self.api_key = api_key or UTRACK_API_KEY
        self.base_url = UTRACK_BASE_URL
        self.session = requests.Session()
        self.session.headers.update({
            'Content-Type': 'application/json',
            'User-Agent': 'UTrackBot/1.0'
        })
    
    def _make_request(self, method: str, endpoint: str, data: dict = None) -> Tuple[bool, dict, str]:
        """
        发送API请求
        
        Args:
            method: HTTP方法
            endpoint: API端点
            data: 请求数据
            
        Returns:
            (success, response_data, error_message)
        """
        url = f"{self.base_url}{endpoint}"
        
        try:
            if method.upper() == "GET":
                response = self.session.get(url, params={'key': self.api_key})
            elif method.upper() == "POST":
                response = self.session.post(url, json=data)
            elif method.upper() == "DELETE":
                response = self.session.delete(url, json=data)
            else:
                return False, {}, f"不支持的HTTP方法: {method}"
            
            logger.info(f"API请求: {method} {url} - 状态码: {response.status_code}")
            
            if response.status_code == 200 or response.status_code == 201:
                try:
                    response_data = response.json()
                    return True, response_data, ""
                except Exception as e:
                    return False, {}, f"解析响应JSON失败: {e}"
            else:
                error_msg = self._get_error_message(response.status_code, response.text)
                return False, {}, error_msg
                
        except requests.exceptions.RequestException as e:
            error_msg = f"网络请求失败: {e}"
            logger.error(error_msg)
            return False, {}, error_msg
        except Exception as e:
            error_msg = f"请求异常: {e}"
            logger.error(error_msg)
            return False, {}, error_msg
    
    def _get_error_message(self, status_code: int, response_text: str) -> str:
        """根据状态码获取错误信息"""
        error_messages = {
            400: "无效的JSON请求体",
            401: "无效的API密钥",
            403: "已达到最大跟踪账户限制",
            404: "无法找到该Twitter账户",
            409: "已经在跟踪该账户",
            500: "服务器内部错误"
        }
        
        base_msg = error_messages.get(status_code, f"HTTP错误 {status_code}")
        
        try:
            response_data = requests.utils.json.loads(response_text)
            if 'message' in response_data:
                return f"{base_msg}: {response_data['message']}"
        except:
            pass
        
        return base_msg
    
    def get_tracked_accounts(self) -> Tuple[bool, List[Dict], str]:
        """
        获取当前跟踪的账户列表
        
        Returns:
            (success, accounts_list, error_message)
        """
        success, response_data, error_msg = self._make_request("GET", "/key/watched")
        
        if not success:
            return False, [], error_msg
        
        if response_data.get('success') and 'trackedAccounts' in response_data:
            return True, response_data['trackedAccounts'], ""
        else:
            return False, [], "响应格式错误"
    
    def add_tracked_account(self, identifier: str, identifier_type: str = "username") -> Tuple[bool, Dict, str]:
        """
        添加跟踪账户
        
        Args:
            identifier: 用户名或ID
            identifier_type: "username" 或 "id"
            
        Returns:
            (success, account_data, error_message)
        """
        if identifier_type not in ["username", "id"]:
            return False, {}, "identifier_type必须是'username'或'id'"
        
        data = {
            "identifier": identifier,
            "type": identifier_type,
            "key": self.api_key
        }
        
        success, response_data, error_msg = self._make_request("POST", "/key/watched", data)
        
        if not success:
            return False, {}, error_msg
        
        if response_data.get('success') and 'trackedAccount' in response_data:
            return True, response_data['trackedAccount'], ""
        else:
            return False, {}, "响应格式错误"
    
    def remove_tracked_account(self, identifier: str, identifier_type: str = "username") -> Tuple[bool, str, str]:
        """
        移除跟踪账户
        
        Args:
            identifier: 用户名或ID
            identifier_type: "username" 或 "id"
            
        Returns:
            (success, message, error_message)
        """
        if identifier_type not in ["username", "id"]:
            return False, "", "identifier_type必须是'username'或'id'"
        
        data = {
            "identifier": identifier,
            "type": identifier_type,
            "key": self.api_key
        }
        
        success, response_data, error_msg = self._make_request("DELETE", "/key/watched", data)
        
        if not success:
            return False, "", error_msg
        
        if response_data.get('success') and 'message' in response_data:
            return True, response_data['message'], ""
        else:
            return False, "", "响应格式错误"
    
    def validate_twitter_username(self, username: str) -> bool:
        """
        验证Twitter用户名格式
        
        Args:
            username: Twitter用户名
            
        Returns:
            是否有效
        """
        if not username:
            return False
        
        # 移除@符号
        username = username.lstrip('@')
        
        # 基本格式验证
        if len(username) < 1 or len(username) > 15:
            return False
        
        # 只能包含字母、数字、下划线
        import re
        if not re.match(r'^[A-Za-z0-9_]+$', username):
            return False
        
        return True
    
    def validate_twitter_id(self, twitter_id: str) -> bool:
        """
        验证Twitter ID格式
        
        Args:
            twitter_id: Twitter ID
            
        Returns:
            是否有效
        """
        if not twitter_id:
            return False
        
        # Twitter ID应该是数字
        return twitter_id.isdigit() 