#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
一键修复和启动脚本 - Twitter监控机器人
"""

import os
import sys
import subprocess
import time
import requests
import signal

def create_env_file():
    """创建.env文件"""
    env_content = """# Telegram Bot配置
TELEGRAM_BOT_TOKEN=your_bot_token_here

# Redis配置
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_DB=0
REDIS_PASSWORD=

# 管理员ID配置（用逗号分隔多个ID）
ADMIN_IDS=7033600780

# 日志配置
LOG_LEVEL=INFO
LOG_FILE=twitter_monitor_bot.log

# 功能限制配置
MAX_TWITTER_USERS_PER_USER=100
MAX_TELEGRAM_USERS_PER_TWITTER=1000

# 机器人运行配置
BOT_TIMEOUT=30
BOT_LONG_POLLING_TIMEOUT=5
BOT_INTERVAL=2
"""
    
    with open('.env', 'w', encoding='utf-8') as f:
        f.write(env_content)
    
    print("✅ .env文件已创建")

def setup_initial_data():
    """测试设置初始数据"""
    try:
        from dotenv import load_dotenv
        load_dotenv()
        
        # 添加当前目录到Python路径
        sys.path.append(os.path.dirname(os.path.abspath(__file__)))
        import twitter_monitor_bot
        
        print("🔧 测试设置初始数据...")
        
        # 添加默认用户到白名单
        default_users = ["test_user"]
        for user in default_users:
            twitter_monitor_bot.add_whitelist_user(user)
            print(f"   添加用户 {user} 到白名单")
        
        print("✅ 初始数据设置完成")
        return True
        
    except Exception as e:
        print(f"⚠️  初始数据设置失败: {e}")
        return False

def check_and_fix():
    """检查并修复问题"""
    print("🔧 检查并修复配置问题...")
    
    # 创建.env文件
    if not os.path.exists('.env'):
        create_env_file()
    
    # 检查Bot Token
    from dotenv import load_dotenv
    load_dotenv()
    
    bot_token = os.getenv('TELEGRAM_BOT_TOKEN')
    if not bot_token or bot_token == 'your_bot_token_here':
        print("⚠️  请编辑.env文件，设置你的Bot Token")
        print("   将 'your_bot_token_here' 替换为从 @BotFather 获取的Token")
        return False
    
    print("✅ 配置检查通过")
    return True

def clean_telegram_api(bot_token):
    """清理Telegram API状态，解决409错误"""
    print("🧹 清理Telegram API状态...")
    
    base_url = f"https://api.telegram.org/bot{bot_token}"
    
    try:
        # 1. 删除webhook设置
        print("   删除webhook设置...")
        response = requests.post(f"{base_url}/deleteWebhook")
        if response.status_code == 200:
            print("   ✅ webhook已删除")
        else:
            print(f"   ⚠️  webhook删除失败: {response.text}")
        
        # 2. 获取并丢弃所有待处理的更新
        print("   清理待处理的更新...")
        response = requests.get(f"{base_url}/getUpdates")
        if response.status_code == 200:
            updates = response.json()
            if updates.get('ok') and updates.get('result'):
                update_count = len(updates['result'])
                if update_count > 0:
                    # 获取最后一个更新的ID
                    last_update_id = updates['result'][-1]['update_id']
                    # 确认更新
                    confirm_response = requests.post(
                        f"{base_url}/getUpdates",
                        params={'offset': last_update_id + 1}
                    )
                    print(f"   ✅ 已清理 {update_count} 个待处理更新")
                else:
                    print("   ✅ 没有待处理的更新")
            else:
                print(f"   ⚠️  获取更新失败: {updates}")
        else:
            print(f"   ❌ 获取更新失败: {response.text}")
        
        # 3. 获取机器人信息验证Token
        print("   验证Bot Token...")
        response = requests.get(f"{base_url}/getMe")
        if response.status_code == 200:
            bot_info = response.json()
            if bot_info.get('ok'):
                bot_name = bot_info['result']['first_name']
                bot_username = bot_info['result']['username']
                print(f"   ✅ Bot验证成功: {bot_name} (@{bot_username})")
                return True
            else:
                print(f"   ❌ Bot验证失败: {bot_info}")
        else:
            print(f"   ❌ Bot验证失败: {response.text}")
        
        return False
        
    except Exception as e:
        print(f"   ❌ 清理过程出错: {e}")
        return False

def run_bot_with_retry():
    """带重试机制的机器人运行"""
    from dotenv import load_dotenv
    load_dotenv()
    
    bot_token = os.getenv('TELEGRAM_BOT_TOKEN')
    if not bot_token or bot_token == 'your_bot_token_here':
        print("❌ 请设置有效的Bot Token")
        return
    
    max_retries = 3
    retry_delay = 30
    
    for attempt in range(max_retries):
        try:
            print(f"🤖 启动机器人 (尝试 {attempt + 1}/{max_retries})")
            
            # 导入并启动机器人
            sys.path.append(os.path.dirname(os.path.abspath(__file__)))
            import twitter_monitor_bot
            
            # 启动机器人
            twitter_monitor_bot.bot.polling(none_stop=True, timeout=60)
            
        except Exception as e:
            error_str = str(e)
            print(f"❌ 机器人运行出错: {error_str}")
            
            if "409" in error_str:
                print("⚠️  检测到409错误，清理API状态...")
                
                # 清理API状态
                if clean_telegram_api(bot_token):
                    print(f"✅ API状态清理完成，等待 {retry_delay} 秒后重试...")
                    time.sleep(retry_delay)
                    retry_delay *= 2  # 指数退避
                else:
                    print("❌ API状态清理失败")
                    break
            else:
                print("❌ 未知错误，停止重试")
                break
        except KeyboardInterrupt:
            print("👋 用户停止机器人")
            break

def show_usage_guide():
    """显示使用指南"""
    print("\n📋 使用指南")
    print("=" * 40)
    
    print("\n1. 添加用户到白名单:")
    print("   • 管理员发送: /start user_用户名")
    print("   • 例如: /start user_test_user")
    
    print("\n2. 机器人功能:")
    print("   • 📝 增加推文监控")
    print("   • ❌ 删除推文监控")
    print("   • 📋 推文用户列表")
    print("   • 🗑️ 清空推文列表")
    print("   • ⚙️ 管理员功能")

def main():
    """主函数"""
    print("🚀 Twitter监控机器人 - 一键启动")
    print("=" * 50)
    
    # 检查Python版本
    if sys.version_info < (3, 7):
        print("❌ 需要Python 3.7或更高版本")
        return
    
    # 检查依赖
    try:
        import telebot
        import redis
        import dotenv
        print("✅ 依赖包已安装")
    except ImportError as e:
        print(f"❌ 缺少依赖包: {e}")
        print("请运行: python3 -m pip install -r requirements.txt")
        return
    
    # 检查Redis
    try:
        import redis
        # 使用明确的连接参数，不依赖.env
        r = redis.Redis(
            host='144.202.4.29',
            port=6379,
            db=0,
            password='Pump#20250206',
            decode_responses=True,
            socket_connect_timeout=5
        )
        r.ping()
        print("✅ Redis连接正常")
    except Exception as e:
        print(f"⚠️  Redis连接失败: {e}")
        print("请确保Redis服务已启动")
        print("macOS: brew services start redis")
        print("Ubuntu: sudo systemctl start redis")
        return
    
    # 修复配置
    if not check_and_fix():
        print("\n📝 请按以下步骤操作：")
        print("1. 在Telegram中找 @BotFather")
        print("2. 发送 /newbot 命令创建机器人")
        print("3. 复制获得的Bot Token")
        print("4. 编辑 .env 文件，替换TELEGRAM_BOT_TOKEN的值")
        print("5. 重新运行此脚本")
        return
    
    # 设置初始数据
    setup_initial_data()
    
    # 显示使用指南
    show_usage_guide()
    
    print("\n🚀 启动机器人...")
    print("按 Ctrl+C 停止机器人")
    print("=" * 50)
    
    # 启动前先清理API状态
    from dotenv import load_dotenv
    load_dotenv()
    bot_token = os.getenv('TELEGRAM_BOT_TOKEN')
    
    if bot_token and bot_token != 'your_bot_token_here':
        print("🧹 启动前清理API状态...")
        clean_telegram_api(bot_token)
        print("⏳ 等待5秒让API状态完全清理...")
        time.sleep(5)
    
    # 使用带重试机制的启动
    run_bot_with_retry()

if __name__ == "__main__":
    main() 