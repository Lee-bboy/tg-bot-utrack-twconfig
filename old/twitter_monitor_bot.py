#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Twitter用户监控Telegram机器人
功能：用户可设置自己要监控的Twitter用户列表，支持增删改查操作
"""

import time
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
import logging
import redis
import json
import os
from typing import Dict, List, Optional

# 导入配置
try:
    from config import *
except ImportError:
    # 如果config.py不存在，使用默认配置
    import os
    from dotenv import load_dotenv
    
    # 加载环境变量
    load_dotenv()
    
    # 配置参数
    TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")
    REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
    REDIS_DB = int(os.getenv("REDIS_DB", "0"))
    REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", None)
    
    # 功能限制
    MAX_TWITTER_USERS_PER_USER = int(os.getenv("MAX_TWITTER_USERS_PER_USER", "100"))
    MAX_TELEGRAM_USERS_PER_TWITTER = int(os.getenv("MAX_TELEGRAM_USERS_PER_TWITTER", "1000"))
    
    # 机器人配置
    BOT_TIMEOUT = int(os.getenv("BOT_TIMEOUT", "30"))
    BOT_LONG_POLLING_TIMEOUT = int(os.getenv("BOT_LONG_POLLING_TIMEOUT", "5"))
    BOT_INTERVAL = int(os.getenv("BOT_INTERVAL", "2"))
    
    # 日志配置
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    LOG_FILE = os.getenv("LOG_FILE", "twitter_monitor_bot.log")

# Redis键名常量（全局定义）
WHITELIST_KEY = "twitter_monitor:whitelist"
TWITTER_USERS_KEY = "twitter_monitor:users"
TWEET_MONITOR_KEY = "twitter_monitor:tweet_users"

# 配置日志
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE, encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# 初始化Telegram Bot
bot = telebot.TeleBot(TELEGRAM_BOT_TOKEN)

# 初始化Redis客户端
try:
    redis_client = redis.Redis(
        host=REDIS_HOST,
        port=REDIS_PORT,
        db=REDIS_DB,
        password=REDIS_PASSWORD,
        decode_responses=True
    )
    # 测试连接
    redis_client.ping()
    logger.info("Redis连接成功")
except Exception as e:
    logger.error(f"Redis连接失败: {e}")
    exit(1)

# 用户状态管理（用于处理多步骤操作）
user_states = {}

class UserState:
    """用户状态类"""
    def __init__(self, state: str, data: dict = None):
        self.state = state
        self.data = data or {}

def set_user_state(user_id: int, state: str, data: dict = None):
    """设置用户状态"""
    user_states[user_id] = UserState(state, data)

def get_user_state(user_id: int) -> Optional[UserState]:
    """获取用户状态"""
    return user_states.get(user_id)

def clear_user_state(user_id: int):
    """清除用户状态"""
    if user_id in user_states:
        del user_states[user_id]

# 管理员ID列表（可以设置多个管理员）
# 从环境变量读取管理员ID，如果没有则使用默认值
admin_ids_str = os.getenv("ADMIN_IDS", "7033600780")
ADMIN_IDS = [int(admin_id.strip()) for admin_id in admin_ids_str.split(",") if admin_id.strip()]

# 动态管理员配置
DYNAMIC_ADMIN_IDS = set()  # 通过URL参数动态添加的管理员ID

def is_user_authorized(username: str) -> bool:
    """检查用户是否在白名单中"""
    try:
        return redis_client.sismember(WHITELIST_KEY, username)
    except Exception as e:
        logger.error(f"检查用户权限时出错: {e}")
        return False

def is_admin(user_id: int) -> bool:
    """检查用户是否为管理员"""
    return user_id in ADMIN_IDS or user_id in DYNAMIC_ADMIN_IDS

def add_dynamic_admin(admin_id: int) -> bool:
    """动态添加管理员"""
    try:
        DYNAMIC_ADMIN_IDS.add(admin_id)
        logger.info(f"动态添加管理员: {admin_id}")
        return True
    except Exception as e:
        logger.error(f"添加动态管理员失败: {e}")
        return False

def remove_dynamic_admin(admin_id: int) -> bool:
    """移除动态管理员"""
    try:
        DYNAMIC_ADMIN_IDS.discard(admin_id)
        logger.info(f"移除动态管理员: {admin_id}")
        return True
    except Exception as e:
        logger.error(f"移除动态管理员失败: {e}")
        return False

def get_all_admin_ids() -> list:
    """获取所有管理员ID列表"""
    return list(ADMIN_IDS) + list(DYNAMIC_ADMIN_IDS)

# 推文监控功能函数

def add_tweet_monitor_user(username: str, twitter_user: str) -> bool:
    """添加推文监控用户"""
    try:
        if not validate_twitter_username(twitter_user):
            return False
        
        # 新的逻辑：key为twitter用户，value为telegram用户列表
        existing_data = redis_client.hget(TWEET_MONITOR_KEY, twitter_user)
        if existing_data:
            telegram_users = json.loads(existing_data)
            if username in telegram_users:
                logger.info(f"用户 {username} 已在监控 {twitter_user}")
                return True
            telegram_users.append(username)
        else:
            telegram_users = [username]
        
        redis_client.hset(TWEET_MONITOR_KEY, twitter_user, json.dumps(telegram_users))
        logger.info(f"用户 {username} 添加推文监控: {twitter_user}")
        return True
    except Exception as e:
        logger.error(f"添加推文监控失败: {e}")
        return False

def remove_tweet_monitor_user(username: str, twitter_user: str) -> bool:
    """删除推文监控用户"""
    try:
        # 新的逻辑：key为twitter用户，value为telegram用户列表
        existing_data = redis_client.hget(TWEET_MONITOR_KEY, twitter_user)
        if existing_data:
            telegram_users = json.loads(existing_data)
            if username in telegram_users:
                telegram_users.remove(username)
                if telegram_users:
                    # 如果还有其他用户监控，更新数据
                    redis_client.hset(TWEET_MONITOR_KEY, twitter_user, json.dumps(telegram_users))
                else:
                    # 如果没有其他用户监控，删除整个条目
                    redis_client.hdel(TWEET_MONITOR_KEY, twitter_user)
                logger.info(f"用户 {username} 删除推文监控: {twitter_user}")
                return True
        return False
    except Exception as e:
        logger.error(f"删除推文监控失败: {e}")
        return False

def get_tweet_monitor_users(username: str) -> List[str]:
    """获取推文监控用户列表"""
    try:
        # 新的逻辑：遍历所有twitter用户，找到被当前用户监控的
        all_twitter_users = redis_client.hgetall(TWEET_MONITOR_KEY)
        user_twitter_list = []
        
        for twitter_user, telegram_users_json in all_twitter_users.items():
            telegram_users = json.loads(telegram_users_json)
            if username in telegram_users:
                user_twitter_list.append(twitter_user)
        
        return user_twitter_list
    except Exception as e:
        logger.error(f"获取推文监控列表失败: {e}")
        return []

def clear_tweet_monitor_users(username: str) -> bool:
    """清空推文监控用户列表"""
    try:
        # 新的逻辑：遍历所有twitter用户，从每个监控列表中移除当前用户
        all_twitter_users = redis_client.hgetall(TWEET_MONITOR_KEY)
        updated = False
        
        for twitter_user, telegram_users_json in all_twitter_users.items():
            telegram_users = json.loads(telegram_users_json)
            if username in telegram_users:
                telegram_users.remove(username)
                if telegram_users:
                    # 如果还有其他用户监控，更新数据
                    redis_client.hset(TWEET_MONITOR_KEY, twitter_user, json.dumps(telegram_users))
                else:
                    # 如果没有其他用户监控，删除整个条目
                    redis_client.hdel(TWEET_MONITOR_KEY, twitter_user)
                updated = True
        
        if updated:
            logger.info(f"用户 {username} 清空推文监控列表")
        
        return updated
    except Exception as e:
        logger.error(f"清空推文监控列表失败: {e}")
        return False



def create_main_menu(user_id: int = None) -> InlineKeyboardMarkup:
    """创建主菜单"""
    keyboard = InlineKeyboardMarkup(row_width=2)
    
    # 推文监控功能
    btn_add_tweet_monitor = InlineKeyboardButton('📝 增加推文监控', callback_data='add_tweet_monitor')
    btn_del_tweet_monitor = InlineKeyboardButton('❌ 删除推文监控', callback_data='delete_tweet_monitor')
    btn_tweet_users = InlineKeyboardButton('📋 推文用户列表', callback_data='list_tweet_users')
    btn_clear_tweet_users = InlineKeyboardButton('🗑️ 清空推文列表', callback_data='clear_tweet_users')
    
    # 添加按钮到键盘
    keyboard.add(btn_add_tweet_monitor, btn_del_tweet_monitor)
    keyboard.add(btn_tweet_users, btn_clear_tweet_users)
    
    # 管理员功能
    if user_id and is_admin(user_id):
        btn_admin = InlineKeyboardButton('⚙️ 管理员功能', callback_data='admin_menu')
        keyboard.add(btn_admin)
    
    return keyboard

def create_admin_menu() -> InlineKeyboardMarkup:
    """创建管理员菜单"""
    keyboard = InlineKeyboardMarkup(row_width=2)
    
    btn_add_whitelist = InlineKeyboardButton('➕ 添加白名单用户', callback_data='admin_add_whitelist')
    btn_remove_whitelist = InlineKeyboardButton('➖ 删除白名单用户', callback_data='admin_remove_whitelist')
    btn_list_whitelist = InlineKeyboardButton('📋 查看白名单', callback_data='admin_list_whitelist')
    btn_stats = InlineKeyboardButton('📊 系统统计', callback_data='admin_stats')
    btn_all_data = InlineKeyboardButton('🔍 查看所有数据', callback_data='admin_all_data')
    btn_clear_all = InlineKeyboardButton('🗑️ 清空所有数据', callback_data='admin_clear_all')
    
    keyboard.add(btn_add_whitelist, btn_remove_whitelist)
    keyboard.add(btn_list_whitelist, btn_stats)
    keyboard.add(btn_all_data, btn_clear_all)
    
    btn_back = InlineKeyboardButton('🔙 返回主菜单', callback_data='back_to_main')
    keyboard.add(btn_back)
    
    return keyboard

def validate_twitter_username(username: str) -> bool:
    """验证Twitter用户名格式"""
    if not username or len(username) > 15:
        return False
    
    # Twitter用户名只能包含字母、数字和下划线
    import re
    pattern = r'^[a-zA-Z0-9_]+$'
    return bool(re.match(pattern, username))

def add_twitter_user_to_redis(twitter_user: str, telegram_user: str) -> bool:
    """添加Twitter用户到Redis"""
    try:
        # 验证Twitter用户名格式
        if not validate_twitter_username(twitter_user):
            logger.warning(f"无效的Twitter用户名格式: {twitter_user}")
            return False
        
        # 检查用户监控数量限制
        current_count = len(get_user_twitter_list(telegram_user))
        if current_count >= MAX_TWITTER_USERS_PER_USER:
            logger.warning(f"用户 {telegram_user} 已达到监控数量限制")
            return False
        
        # 获取现有的监控用户数据
        existing_data = redis_client.hget(TWITTER_USERS_KEY, twitter_user)
        
        if existing_data:
            # 如果已存在，解析现有数据并添加新用户
            telegram_users = json.loads(existing_data)
            if telegram_user in telegram_users:
                logger.info(f"用户 {telegram_user} 已在监控 {twitter_user}")
                return True
            
            # 检查Twitter用户被监控数量限制
            if len(telegram_users) >= MAX_TELEGRAM_USERS_PER_TWITTER:
                logger.warning(f"Twitter用户 {twitter_user} 已达到被监控数量限制")
                return False
            
            telegram_users.append(telegram_user)
        else:
            # 如果不存在，创建新的用户列表
            telegram_users = [telegram_user]
        
        # 保存到Redis
        redis_client.hset(TWITTER_USERS_KEY, twitter_user, json.dumps(telegram_users))
        logger.info(f"添加Twitter用户 {twitter_user} 到监控列表，监控者: {telegram_user}")
        return True
    except Exception as e:
        logger.error(f"添加Twitter用户到Redis时出错: {e}")
        return False

def remove_twitter_user_from_redis(twitter_user: str, telegram_user: str) -> bool:
    """从Redis中删除Twitter用户监控"""
    try:
        # 获取现有的监控用户数据
        existing_data = redis_client.hget(TWITTER_USERS_KEY, twitter_user)
        
        if existing_data:
            telegram_users = json.loads(existing_data)
            if telegram_user in telegram_users:
                telegram_users.remove(telegram_user)
                
                if telegram_users:
                    # 如果还有其他用户监控，更新数据
                    redis_client.hset(TWITTER_USERS_KEY, twitter_user, json.dumps(telegram_users))
                else:
                    # 如果没有其他用户监控，删除整个条目
                    redis_client.hdel(TWITTER_USERS_KEY, twitter_user)
                
                logger.info(f"用户 {telegram_user} 取消监控 {twitter_user}")
                return True
            else:
                logger.warning(f"用户 {telegram_user} 未监控 {twitter_user}")
                return False
        else:
            logger.warning(f"Twitter用户 {twitter_user} 不存在于监控列表中")
            return False
    except Exception as e:
        logger.error(f"从Redis删除Twitter用户时出错: {e}")
        return False

def get_user_twitter_list(telegram_user: str) -> List[str]:
    """获取用户监控的Twitter用户列表"""
    try:
        all_twitter_users = redis_client.hgetall(TWITTER_USERS_KEY)
        user_twitter_list = []
        
        for twitter_user, telegram_users_json in all_twitter_users.items():
            telegram_users = json.loads(telegram_users_json)
            if telegram_user in telegram_users:
                user_twitter_list.append(twitter_user)
        
        return user_twitter_list
    except Exception as e:
        logger.error(f"获取用户Twitter列表时出错: {e}")
        return []

def clear_user_twitter_list(telegram_user: str) -> bool:
    """清空用户的Twitter监控列表"""
    try:
        all_twitter_users = redis_client.hgetall(TWITTER_USERS_KEY)
        updated = False
        
        for twitter_user, telegram_users_json in all_twitter_users.items():
            telegram_users = json.loads(telegram_users_json)
            if telegram_user in telegram_users:
                telegram_users.remove(telegram_user)
                
                if telegram_users:
                    redis_client.hset(TWITTER_USERS_KEY, twitter_user, json.dumps(telegram_users))
                else:
                    redis_client.hdel(TWITTER_USERS_KEY, twitter_user)
                
                updated = True
        
        if updated:
            logger.info(f"清空用户 {telegram_user} 的Twitter监控列表")
        
        return updated
    except Exception as e:
        logger.error(f"清空用户Twitter列表时出错: {e}")
        return False

def search_twitter_user_in_user_list(telegram_user: str, search_term: str) -> List[str]:
    """在用户的监控列表中搜索Twitter用户"""
    try:
        user_twitter_list = get_user_twitter_list(telegram_user)
        search_results = []
        
        for twitter_user in user_twitter_list:
            if search_term.lower() in twitter_user.lower():
                search_results.append(twitter_user)
        
        return search_results
    except Exception as e:
        logger.error(f"搜索Twitter用户时出错: {e}")
        return []

# 管理员功能函数
def add_whitelist_user(username: str) -> bool:
    """添加用户到白名单"""
    try:
        result = redis_client.sadd(WHITELIST_KEY, username)
        if result:
            logger.info(f"管理员添加用户 {username} 到白名单")
        else:
            logger.info(f"用户 {username} 已在白名单中")
        return True
    except Exception as e:
        logger.error(f"添加白名单用户失败: {e}")
        return False

def remove_whitelist_user(username: str) -> bool:
    """从白名单中删除用户"""
    try:
        result = redis_client.srem(WHITELIST_KEY, username)
        if result:
            logger.info(f"管理员从白名单中删除用户 {username}")
        else:
            logger.info(f"用户 {username} 不在白名单中")
        return True
    except Exception as e:
        logger.error(f"删除白名单用户失败: {e}")
        return False

def get_whitelist_users() -> List[str]:
    """获取白名单用户列表"""
    try:
        users = redis_client.smembers(WHITELIST_KEY)
        return sorted(list(users))
    except Exception as e:
        logger.error(f"获取白名单用户列表失败: {e}")
        return []

def get_system_stats() -> Dict:
    """获取系统统计信息"""
    try:
        whitelist_count = redis_client.scard(WHITELIST_KEY)
        tweet_monitor_count = redis_client.hlen(TWEET_MONITOR_KEY)
        
        # 计算总监控关系数
        total_monitoring_relations = 0
        all_data = redis_client.hgetall(TWEET_MONITOR_KEY)
        for telegram_users_json in all_data.values():
            total_monitoring_relations += len(json.loads(telegram_users_json))
        
        return {
            "whitelist_users_count": whitelist_count,
            "tweet_monitor_count": tweet_monitor_count,
            "total_monitoring_relations": total_monitoring_relations
        }
    except Exception as e:
        logger.error(f"获取系统统计信息失败: {e}")
        return {}

def get_all_twitter_monitoring_data() -> Dict[str, List[str]]:
    """获取所有Twitter监控数据"""
    try:
        all_data = redis_client.hgetall(TWEET_MONITOR_KEY)
        result = {}
        for twitter_user, telegram_users_json in all_data.items():
            result[twitter_user] = json.loads(telegram_users_json)
        return result
    except Exception as e:
        logger.error(f"获取Twitter监控数据失败: {e}")
        return {}

def clear_all_data() -> bool:
    """清空所有数据（危险操作）"""
    try:
        redis_client.delete(WHITELIST_KEY)
        redis_client.delete(TWEET_MONITOR_KEY)
        logger.warning("管理员清空所有数据")
        return True
    except Exception as e:
        logger.error(f"清空数据失败: {e}")
        return False

# 处理 /start 命令
@bot.message_handler(commands=['start'])
def send_welcome(message):
    username = message.from_user.username
    user_id = message.from_user.id
    
    logger.info(f"用户 {username} ({user_id}) 启动机器人")
    
    if not username:
        bot.reply_to(message, "❌ 抱歉，您的Telegram账号没有设置用户名，无法使用此机器人。")
        return
    
    # 检查是否有start参数
    start_param = None
    if message.text and ' ' in message.text:
        start_param = message.text.split(' ', 1)[1].strip()
    
    # 处理start参数
    if start_param:
        handle_start_parameter(message, start_param, username, user_id)
        return
    
    # 正常启动流程
    if is_user_authorized(username):
        welcome_text = f"""
🤖 欢迎使用Twitter监控机器人！

👤 您的名称: @{username}
🆔 您的ID: {user_id}

📋 功能说明:
• 推文用户监控管理
• 添加/删除监控用户
• 查看监控列表
• 清空监控列表

请选择功能:
        """
        
        bot.send_message(
            message.chat.id,
            welcome_text,
            reply_markup=create_main_menu(user_id)
        )
    else:
        bot.reply_to(message, "❌ 抱歉，您没有使用此机器人的权限。请联系管理员添加您到白名单。")

def handle_start_parameter(message, start_param: str, username: str, user_id: int):
    """处理start参数"""
    logger.info(f"处理start参数: {start_param} for user {username} ({user_id})")
    
    # 解析参数
    if start_param.startswith('admin'):
        # 格式: admin1234567890 或 admin_1234567890
        try:
            # 提取管理员ID
            if start_param.startswith('admin_'):
                admin_id_str = start_param[6:]  # 去掉 'admin_'
            else:
                admin_id_str = start_param[5:]  # 去掉 'admin'
            
            admin_id = int(admin_id_str)
            
            # 验证管理员ID是否有效
            if admin_id <= 0:
                bot.reply_to(message, "❌ 无效的管理员ID格式。")
                return
            
            # 检查当前用户是否已经是管理员
            if is_admin(user_id):
                bot.reply_to(message, "✅ 您已经是管理员了！")
                return
            
            # 添加动态管理员
            if add_dynamic_admin(admin_id):
                # 同时添加到白名单
                if add_whitelist_user(username):
                    welcome_text = f"""
🎉 恭喜！您已被设置为管理员！

👤 用户: @{username}
🆔 用户ID: {user_id}
🔑 管理员ID: {admin_id}

⚙️ 您现在拥有管理员权限，可以：
• 管理白名单用户
• 查看系统统计
• 管理所有监控数据
• 执行系统维护操作

请选择以下操作：
                    """
                    
                    bot.send_message(
                        message.chat.id,
                        welcome_text,
                        reply_markup=create_main_menu(user_id)
                    )
                else:
                    bot.reply_to(message, "⚠️ 管理员设置成功，但添加到白名单失败。")
            else:
                bot.reply_to(message, "❌ 管理员设置失败，请检查ID是否正确。")
                
        except ValueError:
            bot.reply_to(message, "❌ 无效的管理员ID格式。正确格式：/start admin1234567890")
    
    elif start_param.startswith('user'):
        # 格式: user_username 或 userusername
        try:
            # 提取用户名
            if start_param.startswith('user_'):
                target_username = start_param[5:]  # 去掉 'user_'
            else:
                target_username = start_param[4:]  # 去掉 'user'
            
            # 验证用户名是否有效
            if not target_username or len(target_username) < 3:
                bot.reply_to(message, "❌ 无效的用户名格式。用户名至少需要3个字符。")
                return
            
            # 检查当前用户是否已经是管理员
            if not is_admin(user_id):
                bot.reply_to(message, "❌ 您没有管理员权限，无法添加其他用户。")
                return
            
            # 添加用户到白名单
            if add_whitelist_user(target_username):
                welcome_text = f"""
✅ 用户添加成功！

👤 添加的用户: @{target_username}
👤 操作管理员: @{username}
🆔 管理员ID: {user_id}

📋 用户功能说明:
• 添加要监控的Twitter用户
• 删除不需要的监控用户
• 查看当前监控列表
• 清空监控列表

请选择以下操作：
                """
                
                bot.send_message(
                    message.chat.id,
                    welcome_text,
                    reply_markup=create_main_menu(user_id)
                )
            else:
                bot.reply_to(message, f"❌ 添加用户 @{target_username} 失败，请重试。")
                
        except Exception as e:
            bot.reply_to(message, f"❌ 添加用户失败: {e}\n\n正确格式：/start user_username 或 /start userusername")
    
    else:
        # 未知参数
        bot.reply_to(message, f"❌ 未知的start参数: {start_param}\n\n支持的格式：\n• /start admin1234567890 - 设置管理员\n• /start user_username - 添加用户到白名单")

# 处理内联按钮点击事件
@bot.callback_query_handler(func=lambda call: True)
def handle_callback_query(call):
    username = call.from_user.username
    user_id = call.from_user.id
    
    if not username or not is_user_authorized(username):
        bot.answer_callback_query(call.id, "❌ 您没有使用此机器人的权限")
        return
    
    # 取消默认的loading状态
    bot.answer_callback_query(call.id)
    
    if call.data == 'back_to_main':
        bot.edit_message_text(
            "🤖 Twitter监控机器人\n\n请选择功能：",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=create_main_menu(user_id)
        )
    

    
    # 推文监控功能
    elif call.data == 'add_tweet_monitor':
        set_user_state(user_id, 'waiting_tweet_monitor_user')
        bot.send_message(
            call.message.chat.id,
            "📝 请输入要监控推文的Twitter用户名（不需要包含@符号）：\n\n例如：elonmusk"
        )
    
    elif call.data == 'delete_tweet_monitor':
        tweet_users = get_tweet_monitor_users(username)
        if not tweet_users:
            bot.send_message(
                call.message.chat.id,
                "📭 您当前没有监控任何推文用户。",
                reply_markup=create_main_menu(user_id)
            )
            return
        
        keyboard = InlineKeyboardMarkup(row_width=1)
        for twitter_user in tweet_users:
            btn = InlineKeyboardButton(
                f"❌ {twitter_user}",
                callback_data=f'delete_tweet_{twitter_user}'
            )
            keyboard.add(btn)
        
        btn_back = InlineKeyboardButton('🔙 返回主菜单', callback_data='back_to_main')
        keyboard.add(btn_back)
        
        bot.edit_message_text(
            "🗑️ 请选择要删除的推文监控用户：",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=keyboard
        )
    
    elif call.data == 'list_tweet_users':
        tweet_users = get_tweet_monitor_users(username)
        if tweet_users:
            list_text = f"📋 您当前监控的推文用户列表：\n\n"
            for i, twitter_user in enumerate(tweet_users, 1):
                list_text += f"{i}. @{twitter_user}\n"
            list_text += f"\n总计：{len(tweet_users)} 个用户"
        else:
            list_text = "📭 您当前没有监控任何推文用户。"
        
        keyboard = InlineKeyboardMarkup()
        btn_back = InlineKeyboardButton('🔙 返回主菜单', callback_data='back_to_main')
        keyboard.add(btn_back)
        
        bot.edit_message_text(
            list_text,
            call.message.chat.id,
            call.message.message_id,
            reply_markup=keyboard
        )
    
    elif call.data == 'clear_tweet_users':
        keyboard = InlineKeyboardMarkup(row_width=2)
        btn_confirm = InlineKeyboardButton('✅ 确认清空', callback_data='confirm_clear_tweet_users')
        btn_cancel = InlineKeyboardButton('❌ 取消', callback_data='back_to_main')
        keyboard.add(btn_confirm, btn_cancel)
        
        bot.edit_message_text(
            "⚠️ 确定要清空您的所有推文监控列表吗？\n\n此操作不可撤销！",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=keyboard
        )
    
    elif call.data == 'confirm_clear_tweet_users':
        if clear_tweet_monitor_users(username):
            bot.edit_message_text(
                "✅ 已成功清空您的推文监控列表！",
                call.message.chat.id,
                call.message.message_id,
                reply_markup=create_main_menu(user_id)
            )
        else:
            bot.edit_message_text(
                "❌ 清空操作失败，请重试。",
                call.message.chat.id,
                call.message.message_id,
                reply_markup=create_main_menu(user_id)
            )
    

    
    # 管理员功能处理
    elif call.data == 'admin_menu':
        if not is_admin(user_id):
            bot.answer_callback_query(call.id, "❌ 您没有管理员权限")
            return
        
        bot.edit_message_text(
            "⚙️ 管理员功能菜单\n\n请选择操作：",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=create_admin_menu()
        )
    
    elif call.data == 'admin_add_whitelist':
        if not is_admin(user_id):
            bot.answer_callback_query(call.id, "❌ 您没有管理员权限")
            return
        
        set_user_state(user_id, 'admin_waiting_add_whitelist')
        bot.send_message(
            call.message.chat.id,
            "📝 请输入要添加到白名单的用户名："
        )
    
    elif call.data == 'admin_remove_whitelist':
        if not is_admin(user_id):
            bot.answer_callback_query(call.id, "❌ 您没有管理员权限")
            return
        
        whitelist_users = get_whitelist_users()
        if not whitelist_users:
            bot.send_message(
                call.message.chat.id,
                "📭 白名单为空。",
                reply_markup=create_admin_menu()
            )
            return
        
        # 创建删除选项键盘
        keyboard = InlineKeyboardMarkup(row_width=1)
        for username in whitelist_users:
            btn = InlineKeyboardButton(
                f"❌ {username}",
                callback_data=f'admin_delete_whitelist_{username}'
            )
            keyboard.add(btn)
        
        btn_back = InlineKeyboardButton('🔙 返回管理员菜单', callback_data='admin_menu')
        keyboard.add(btn_back)
        
        bot.edit_message_text(
            "🗑️ 请选择要从白名单中删除的用户：",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=keyboard
        )
    
    elif call.data == 'admin_list_whitelist':
        if not is_admin(user_id):
            bot.answer_callback_query(call.id, "❌ 您没有管理员权限")
            return
        
        whitelist_users = get_whitelist_users()
        if whitelist_users:
            list_text = f"📋 白名单用户列表 (共{len(whitelist_users)}人)：\n\n"
            for i, username in enumerate(whitelist_users, 1):
                list_text += f"{i}. {username}\n"
        else:
            list_text = "📭 白名单为空。"
        
        keyboard = InlineKeyboardMarkup()
        btn_back = InlineKeyboardButton('🔙 返回管理员菜单', callback_data='admin_menu')
        keyboard.add(btn_back)
        
        bot.edit_message_text(
            list_text,
            call.message.chat.id,
            call.message.message_id,
            reply_markup=keyboard
        )
    
    elif call.data == 'admin_stats':
        if not is_admin(user_id):
            bot.answer_callback_query(call.id, "❌ 您没有管理员权限")
            return
        
        stats = get_system_stats()
        if stats:
            stats_text = f"📊 系统统计信息：\n\n"
            stats_text += f"• 白名单用户数：{stats.get('whitelist_users_count', 0)}\n"
            stats_text += f"• 推文监控用户数：{stats.get('tweet_monitor_count', 0)}\n"
            stats_text += f"• 总监控关系数：{stats.get('total_monitoring_relations', 0)}\n"
        else:
            stats_text = "❌ 获取统计信息失败"
        
        keyboard = InlineKeyboardMarkup()
        btn_back = InlineKeyboardButton('🔙 返回管理员菜单', callback_data='admin_menu')
        keyboard.add(btn_back)
        
        bot.edit_message_text(
            stats_text,
            call.message.chat.id,
            call.message.message_id,
            reply_markup=keyboard
        )
    
    elif call.data == 'admin_all_data':
        if not is_admin(user_id):
            bot.answer_callback_query(call.id, "❌ 您没有管理员权限")
            return
        
        data = get_all_twitter_monitoring_data()
        if data:
            data_text = f"🔍 所有Twitter监控数据 (共{len(data)}个Twitter用户)：\n\n"
            for twitter_user, telegram_users in data.items():
                data_text += f"@{twitter_user} -> {', '.join(telegram_users)}\n"
        else:
            data_text = "📭 没有监控数据"
        
        keyboard = InlineKeyboardMarkup()
        btn_back = InlineKeyboardButton('🔙 返回管理员菜单', callback_data='admin_menu')
        keyboard.add(btn_back)
        
        bot.edit_message_text(
            data_text,
            call.message.chat.id,
            call.message.message_id,
            reply_markup=keyboard
        )
    
    elif call.data == 'admin_clear_all':
        if not is_admin(user_id):
            bot.answer_callback_query(call.id, "❌ 您没有管理员权限")
            return
        
        keyboard = InlineKeyboardMarkup(row_width=2)
        btn_confirm = InlineKeyboardButton('✅ 确认清空', callback_data='admin_confirm_clear')
        btn_cancel = InlineKeyboardButton('❌ 取消', callback_data='admin_menu')
        keyboard.add(btn_confirm, btn_cancel)
        
        bot.edit_message_text(
            "⚠️ 确定要清空所有数据吗？\n\n此操作不可撤销！",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=keyboard
        )
    
    elif call.data == 'admin_confirm_clear':
        if not is_admin(user_id):
            bot.answer_callback_query(call.id, "❌ 您没有管理员权限")
            return
        
        if clear_all_data():
            bot.edit_message_text(
                "✅ 已成功清空所有数据！",
                call.message.chat.id,
                call.message.message_id,
                reply_markup=create_admin_menu()
            )
        else:
            bot.edit_message_text(
                "❌ 清空操作失败，请重试。",
                call.message.chat.id,
                call.message.message_id,
                reply_markup=create_admin_menu()
            )
    
    elif call.data.startswith('admin_delete_whitelist_'):
        if not is_admin(user_id):
            bot.answer_callback_query(call.id, "❌ 您没有管理员权限")
            return
        
        username = call.data.replace('admin_delete_whitelist_', '')
        if remove_whitelist_user(username):
            bot.answer_callback_query(call.id, f"✅ 已从白名单中删除 {username}")
            # 重新显示删除选项
            whitelist_users = get_whitelist_users()
            if not whitelist_users:
                bot.edit_message_text(
                    "📭 白名单为空。",
                    call.message.chat.id,
                    call.message.message_id,
                    reply_markup=create_admin_menu()
                )
                return
            
            keyboard = InlineKeyboardMarkup(row_width=1)
            for user in whitelist_users:
                btn = InlineKeyboardButton(
                    f"❌ {user}",
                    callback_data=f'admin_delete_whitelist_{user}'
                )
                keyboard.add(btn)
            
            btn_back = InlineKeyboardButton('🔙 返回管理员菜单', callback_data='admin_menu')
            keyboard.add(btn_back)
            
            bot.edit_message_text(
                "🗑️ 请选择要从白名单中删除的用户：",
                call.message.chat.id,
                call.message.message_id,
                reply_markup=keyboard
            )
        else:
            bot.answer_callback_query(call.id, f"❌ 删除 {username} 失败")
    

    
    # 推文监控删除操作处理
    elif call.data.startswith('delete_tweet_'):
        twitter_user = call.data.replace('delete_tweet_', '')
        if remove_tweet_monitor_user(username, twitter_user):
            bot.answer_callback_query(call.id, f"✅ 已从推文监控中删除 @{twitter_user}")
            # 重新显示删除选项
            tweet_users = get_tweet_monitor_users(username)
            if not tweet_users:
                bot.edit_message_text(
                    "📭 您当前没有监控任何推文用户。",
                    call.message.chat.id,
                    call.message.message_id,
                    reply_markup=create_main_menu(user_id)
                )
                return
            
            keyboard = InlineKeyboardMarkup(row_width=1)
            for user in tweet_users:
                btn = InlineKeyboardButton(
                    f"❌ {user}",
                    callback_data=f'delete_tweet_{user}'
                )
                keyboard.add(btn)
            
            btn_back = InlineKeyboardButton('🔙 返回主菜单', callback_data='back_to_main')
            keyboard.add(btn_back)
            
            bot.edit_message_text(
                "🗑️ 请选择要删除的推文监控用户：",
                call.message.chat.id,
                call.message.message_id,
                reply_markup=keyboard
            )
        else:
            bot.answer_callback_query(call.id, f"❌ 删除 @{twitter_user} 失败")

# 处理文本消息
@bot.message_handler(func=lambda message: True)
def handle_text_message(message):
    username = message.from_user.username
    user_id = message.from_user.id
    text = message.text.strip()
    
    if not username or not is_user_authorized(username):
        bot.reply_to(message, "❌ 您没有使用此机器人的权限")
        return
    
    user_state = get_user_state(user_id)
    if not user_state:
        bot.reply_to(message, "请使用菜单进行操作。", reply_markup=create_main_menu())
        return
    
    if user_state.state == 'admin_waiting_add_whitelist':
        if not is_admin(user_id):
            bot.reply_to(message, "❌ 您没有管理员权限")
            clear_user_state(user_id)
            return
        
        if not text:
            bot.reply_to(message, "❌ 请输入有效的用户名")
            return
        
        username = text.strip()
        if add_whitelist_user(username):
            bot.reply_to(
                message,
                f"✅ 已成功添加用户 {username} 到白名单！",
                reply_markup=create_admin_menu()
            )
        else:
            bot.reply_to(
                message,
                f"❌ 添加用户 {username} 失败，请重试。",
                reply_markup=create_admin_menu()
            )
        
        clear_user_state(user_id)
    
    # 推文监控状态处理
    elif user_state.state == 'waiting_tweet_monitor_user':
        if not text:
            bot.reply_to(message, "❌ 请输入有效的Twitter用户名")
            return
        
        twitter_user = text.replace('@', '').strip()
        if add_tweet_monitor_user(username, twitter_user):
            bot.reply_to(
                message,
                f"✅ 已成功添加 @{twitter_user} 到推文监控列表！",
                reply_markup=create_main_menu(user_id)
            )
        else:
            bot.reply_to(
                message,
                f"❌ 添加 @{twitter_user} 失败，请重试。",
                reply_markup=create_main_menu(user_id)
            )
        
        clear_user_state(user_id)
    
    else:
        bot.reply_to(message, "请使用菜单进行操作。", reply_markup=create_main_menu(user_id))

# 处理 /help 命令
@bot.message_handler(commands=['help'])
def send_help(message):
    username = message.from_user.username
    
    if not username or not is_user_authorized(username):
        bot.reply_to(message, "❌ 您没有使用此机器人的权限")
        return
    
    user_id = message.from_user.id
    
    if is_admin(user_id):
        help_text = """
🤖 Twitter用户监控机器人 - 管理员帮助信息

📋 普通功能：
• ➕ 添加监控用户：添加要监控的Twitter用户
• ➖ 删除监控用户：删除不需要的监控用户
• 📋 查看监控列表：显示当前监控的所有用户
• 🔍 搜索监控用户：在监控列表中搜索特定用户
• 🗑️ 清空监控列表：删除所有监控用户

⚙️ 管理员功能：
• 添加白名单用户：授权新用户使用机器人
• 删除白名单用户：取消用户权限
• 查看白名单：显示所有授权用户
• 系统统计：查看系统使用情况
• 查看所有数据：查看所有监控关系
• 清空所有数据：清空整个系统数据

💡 使用提示：
• Twitter用户名不需要包含@符号
• 您可以监控多个Twitter用户
• 所有数据都安全存储在Redis中
• 管理员可以管理所有用户和数据

🛠️ 其他命令：
• /start - 启动机器人
• /help - 显示此帮助信息
        """
        bot.reply_to(message, help_text, reply_markup=create_main_menu(user_id))
    else:
        help_text = """
🤖 Twitter用户监控机器人 - 帮助信息

📋 功能说明：
• ➕ 添加监控用户：添加要监控的Twitter用户
• ➖ 删除监控用户：删除不需要的监控用户
• 📋 查看监控列表：显示当前监控的所有用户
• 🔍 搜索监控用户：在监控列表中搜索特定用户
• 🗑️ 清空监控列表：删除所有监控用户

💡 使用提示：
• Twitter用户名不需要包含@符号
• 您可以监控多个Twitter用户
• 所有数据都安全存储在Redis中
• 只有白名单用户可以访问此机器人

🛠️ 其他命令：
• /start - 启动机器人
• /help - 显示此帮助信息
        """
        bot.reply_to(message, help_text, reply_markup=create_main_menu(user_id))

# 处理 /admins 命令
@bot.message_handler(commands=['admins'])
def show_admins(message):
    username = message.from_user.username
    user_id = message.from_user.id
    
    if not username:
        bot.reply_to(message, "❌ 抱歉，您的Telegram账号没有设置用户名，无法使用此机器人。")
        return
    
    if not is_admin(user_id):
        bot.reply_to(message, "❌ 抱歉，您没有管理员权限。")
        return
    
    all_admin_ids = get_all_admin_ids()
    
    admin_text = f"""
👑 管理员列表

📊 管理员总数: {len(all_admin_ids)}

🔧 固定管理员:
"""
    
    for admin_id in ADMIN_IDS:
        admin_text += f"• {admin_id}\n"
    
    if DYNAMIC_ADMIN_IDS:
        admin_text += f"\n🔄 动态管理员:\n"
        for admin_id in DYNAMIC_ADMIN_IDS:
            admin_text += f"• {admin_id}\n"
    else:
        admin_text += f"\n🔄 动态管理员: 无\n"
    
    admin_text += f"""
📝 说明:
• 固定管理员: 在代码中预设的管理员
• 动态管理员: 通过 /start admin1234567890 添加的管理员
• 当前用户ID: {user_id}

🔑 设置管理员命令:
• /start admin1234567890 - 设置管理员
• /start user1234567890 - 添加用户到白名单
    """
    
    bot.reply_to(message, admin_text)

def check_configuration():
    """检查配置是否正确"""
    errors = []
    
    if TELEGRAM_BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
        errors.append("请设置有效的TELEGRAM_BOT_TOKEN")
    
    if not REDIS_HOST:
        errors.append("REDIS_HOST不能为空")
    
    if REDIS_PORT <= 0 or REDIS_PORT > 65535:
        errors.append("REDIS_PORT必须在1-65535之间")
    
    if REDIS_DB < 0:
        errors.append("REDIS_DB不能为负数")
    
    if errors:
        logger.error("❌ 配置错误:")
        for error in errors:
            logger.error(f"  - {error}")
        return False
    
    return True

# 启动机器人
if __name__ == '__main__':
    logger.info("Twitter监控机器人启动中...")
    
    # 检查配置
    if not check_configuration():
        logger.error("❌ 配置检查失败，程序退出")
        exit(1)
    
    # 检查Redis连接
    try:
        redis_client.ping()
        logger.info("✅ Redis连接正常")
    except Exception as e:
        logger.error(f"❌ Redis连接失败: {e}")
        exit(1)
    
    logger.info("🤖 机器人已启动，开始监听消息...")
    
    while True:
        try:
            bot.polling(
                none_stop=True,
                timeout=BOT_TIMEOUT,
                long_polling_timeout=BOT_LONG_POLLING_TIMEOUT,
                interval=BOT_INTERVAL
            )
        except Exception as e:
            error_str = str(e)
            logger.error(f"机器人运行异常: {error_str}")
            
            # 检查是否是409错误
            if "409" in error_str:
                logger.warning("检测到409错误，清理API状态...")
                try:
                    # 清理API状态
                    base_url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"
                    
                    # 删除webhook
                    import requests
                    requests.post(f"{base_url}/deleteWebhook")
                    
                    # 清理更新
                    response = requests.get(f"{base_url}/getUpdates")
                    if response.status_code == 200:
                        data = response.json()
                        if data.get('ok') and data.get('result'):
                            updates = data['result']
                            if updates:
                                last_id = updates[-1]['update_id']
                                requests.post(f"{base_url}/getUpdates", params={'offset': last_id + 1})
                                logger.info(f"已清理 {len(updates)} 个待处理更新")
                    
                    logger.info("API状态清理完成，等待30秒后重试...")
                    time.sleep(30)
                except Exception as cleanup_error:
                    logger.error(f"清理API状态失败: {cleanup_error}")
                    time.sleep(10)
            else:
                logger.info("3秒后尝试重连...")
                time.sleep(3) 