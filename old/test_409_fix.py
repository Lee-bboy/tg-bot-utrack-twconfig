#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试409错误修复
"""

import os
import requests
from dotenv import load_dotenv

def test_409_fix():
    """测试409错误修复"""
    print("🧪 测试409错误修复...")
    
    # 加载配置
    load_dotenv()
    bot_token = os.getenv('TELEGRAM_BOT_TOKEN')
    
    if not bot_token or bot_token == 'your_bot_token_here':
        print("❌ 请设置有效的Bot Token")
        return False
    
    base_url = f"https://api.telegram.org/bot{bot_token}"
    
    try:
        # 1. 测试删除webhook
        print("1. 测试删除webhook...")
        response = requests.post(f"{base_url}/deleteWebhook")
        if response.status_code == 200:
            result = response.json()
            print(f"   ✅ webhook删除成功: {result}")
        else:
            print(f"   ❌ webhook删除失败: {response.text}")
            return False
        
        # 2. 测试获取更新
        print("2. 测试获取更新...")
        response = requests.get(f"{base_url}/getUpdates")
        if response.status_code == 200:
            data = response.json()
            if data.get('ok'):
                updates = data.get('result', [])
                print(f"   ✅ 获取更新成功，有 {len(updates)} 个更新")
                
                if updates:
                    last_id = updates[-1]['update_id']
                    # 确认更新
                    confirm_response = requests.post(
                        f"{base_url}/getUpdates",
                        params={'offset': last_id + 1}
                    )
                    print(f"   ✅ 已确认 {len(updates)} 个更新")
            else:
                print(f"   ❌ 获取更新失败: {data}")
                return False
        else:
            print(f"   ❌ 获取更新失败: {response.text}")
            return False
        
        # 3. 测试获取机器人信息
        print("3. 测试获取机器人信息...")
        response = requests.get(f"{base_url}/getMe")
        if response.status_code == 200:
            data = response.json()
            if data.get('ok'):
                bot_info = data['result']
                print(f"   ✅ Bot信息: {bot_info['first_name']} (@{bot_info['username']})")
            else:
                print(f"   ❌ 获取Bot信息失败: {data}")
                return False
        else:
            print(f"   ❌ 获取Bot信息失败: {response.text}")
            return False
        
        print("\n✅ 所有测试通过！409错误修复功能正常")
        return True
        
    except Exception as e:
        print(f"❌ 测试过程出错: {e}")
        return False

if __name__ == "__main__":
    if test_409_fix():
        print("\n🎉 现在可以安全启动机器人了:")
        print("python3 fix_and_start.py")
    else:
        print("\n❌ 测试失败，请检查配置") 