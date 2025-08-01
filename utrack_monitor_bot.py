#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Twitter用户监控Telegram机器人 - 基于utrack API
功能：用户可设置自己要监控的Twitter用户列表，支持增删改查操作
"""

import time
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
import logging
import json
import os
import redis
from typing import Dict, List, Optional, Tuple
from datetime import datetime

# 导入配置和API
from config import *
from utrack_api import UTrackAPI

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

# 初始化utrack API
utrack_api = UTrackAPI()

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

def is_user_authorized(username: str) -> bool:
    """检查用户是否在白名单中"""
    try:
        return redis_client.sismember(WHITELIST_KEY, username)
    except Exception as e:
        logger.error(f"检查用户权限时出错: {e}")
        return False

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

def init_default_admins_to_whitelist():
    """初始化默认管理员到白名单"""
    try:
        # 这里需要根据管理员ID获取对应的用户名
        # 由于Telegram Bot API无法直接通过ID获取用户名
        # 我们可以在配置中添加默认管理员的用户名
        default_admin_usernames = []
        
        # 从环境变量获取默认管理员用户名（可选）
        admin_usernames_str = os.getenv("ADMIN_USERNAMES", "")
        if admin_usernames_str:
            default_admin_usernames = [username.strip() for username in admin_usernames_str.split(",") if username.strip()]
        
        # 添加默认管理员用户名到白名单
        for username in default_admin_usernames:
            if username and not is_user_authorized(username):
                add_whitelist_user(username)
                logger.info(f"初始化默认管理员到白名单: {username}")
        
        logger.info("默认管理员白名单初始化完成")
    except Exception as e:
        logger.error(f"初始化默认管理员白名单失败: {e}")

def create_main_menu(user_id: int = None) -> InlineKeyboardMarkup:
    """创建主菜单"""
    markup = InlineKeyboardMarkup(row_width=2)
    
    # 普通用户菜单
    markup.add(
        InlineKeyboardButton("📋 查看监控列表", callback_data="view_accounts"),
        InlineKeyboardButton("➕ 添加监控账户", callback_data="add_account")
    )
    markup.add(
        InlineKeyboardButton("❌ 移除监控账户", callback_data="remove_account"),
        InlineKeyboardButton("🔍 搜索账户", callback_data="search_account")
    )
    markup.add(
        InlineKeyboardButton("📊 系统状态", callback_data="system_stats"),
        InlineKeyboardButton("❓ 帮助", callback_data="help")
    )
    
    # 管理员菜单
    if user_id and is_admin(user_id):
        markup.add(
            InlineKeyboardButton("⚙️ 管理员菜单", callback_data="admin_menu")
        )
    
    return markup

def create_admin_menu() -> InlineKeyboardMarkup:
    """创建管理员菜单"""
    markup = InlineKeyboardMarkup(row_width=2)
    
    markup.add(
        InlineKeyboardButton("➕ 添加白名单用户", callback_data="admin_add_whitelist"),
        InlineKeyboardButton("➖ 删除白名单用户", callback_data="admin_remove_whitelist")
    )
    markup.add(
        InlineKeyboardButton("📋 查看白名单", callback_data="admin_list_whitelist"),
        InlineKeyboardButton("📊 系统统计", callback_data="admin_stats")
    )
    markup.add(
        InlineKeyboardButton("🔍 查看所有数据", callback_data="admin_all_data"),
        InlineKeyboardButton("🗑️ 清空所有数据", callback_data="admin_clear_all")
    )
    markup.add(
        InlineKeyboardButton("👑 管理员列表", callback_data="admin_list_admins"),
        InlineKeyboardButton("🔄 刷新数据", callback_data="refresh_data")
    )
    markup.add(
        InlineKeyboardButton("⬅️ 返回主菜单", callback_data="main_menu")
    )
    
    return markup

def format_account_list(accounts: List[Dict]) -> str:
    """格式化账户列表"""
    if not accounts:
        return "📋 当前没有监控任何Twitter账户"
    
    result = "📋 当前监控的Twitter账户列表：\n\n"
    
    for i, account in enumerate(accounts, 1):
        username = account.get('twitterUsername', 'Unknown')
        twitter_id = account.get('twitterId', 'Unknown')
        created_at = account.get('createdAt', 'Unknown')
        
        # 格式化创建时间
        try:
            dt = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
            created_str = dt.strftime('%Y-%m-%d %H:%M')
        except:
            created_str = created_at
        
        result += f"{i}. @{username}\n"
        result += f"   ID: {twitter_id}\n"
        result += f"   添加时间: {created_str}\n\n"
    
    return result

def get_system_stats() -> str:
    """获取系统统计信息"""
    success, accounts, error_msg = utrack_api.get_tracked_accounts()
    
    if not success:
        return f"❌ 获取系统状态失败: {error_msg}"
    
    total_accounts = len(accounts)
    
    stats = f"📊 系统状态统计\n\n"
    stats += f"🔢 监控账户总数: {total_accounts}\n"
    stats += f"📅 统计时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
    stats += f"🔑 API密钥: {UTRACK_API_KEY[:8]}...\n"
    stats += f"👑 管理员总数: {len(get_all_admin_ids())}\n"
    stats += f"📝 动态管理员: {len(DYNAMIC_ADMIN_IDS)}\n"
    stats += f"📋 白名单用户数: {redis_client.scard(WHITELIST_KEY)}\n"
    
    if total_accounts > 0:
        # 计算最近添加的账户
        try:
            latest_account = max(accounts, key=lambda x: x.get('createdAt', ''))
            latest_time = datetime.fromisoformat(latest_account['createdAt'].replace('Z', '+00:00'))
            stats += f"🆕 最近添加: @{latest_account['twitterUsername']} ({latest_time.strftime('%Y-%m-%d %H:%M')})\n"
        except:
            pass
    
    return stats

def get_all_twitter_monitoring_data() -> Dict[str, List[str]]:
    """获取所有Twitter监控数据"""
    success, accounts, error_msg = utrack_api.get_tracked_accounts()
    
    if not success:
        return {}
    
    result = {}
    for account in accounts:
        username = account.get('twitterUsername', 'Unknown')
        twitter_id = account.get('twitterId', 'Unknown')
        created_at = account.get('createdAt', 'Unknown')
        result[username] = {
            'id': twitter_id,
            'created_at': created_at
        }
    
    return result

def clear_all_data() -> bool:
    """清空所有数据（危险操作）"""
    try:
        # 获取所有监控账户
        success, accounts, error_msg = utrack_api.get_tracked_accounts()
        
        if not success:
            logger.error(f"获取账户列表失败: {error_msg}")
            return False
        
        # 逐个删除所有账户
        deleted_count = 0
        for account in accounts:
            twitter_id = account.get('twitterId', '')
            if twitter_id:
                success, message, error_msg = utrack_api.remove_tracked_account(twitter_id, "id")
                if success:
                    deleted_count += 1
                else:
                    logger.warning(f"删除账户 {account.get('twitterUsername', 'Unknown')} 失败: {error_msg}")
        
        logger.warning(f"管理员清空所有数据，删除了 {deleted_count} 个账户")
        return True
    except Exception as e:
        logger.error(f"清空数据失败: {e}")
        return False

@bot.message_handler(commands=['start'])
def send_welcome(message):
    """处理/start命令"""
    user_id = message.from_user.id
    username = message.from_user.username or message.from_user.first_name
    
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
• Twitter账户监控管理
• 添加/删除监控账户
• 查看监控列表
• 搜索账户信息
• 系统状态查看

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
    """处理start命令的参数"""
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
                bot.reply_to(message, "❌ 设置管理员失败。")
        except ValueError:
            bot.reply_to(message, "❌ 无效的管理员ID格式。")
    
    elif start_param.startswith('user'):
        # 格式: user1234567890 或 user_1234567890
        try:
            # 提取用户ID
            if start_param.startswith('user_'):
                target_user_id_str = start_param[5:]  # 去掉 'user_'
            else:
                target_user_id_str = start_param[4:]  # 去掉 'user'
            
            target_user_id = int(target_user_id_str)
            
            # 验证用户ID是否有效
            if target_user_id <= 0:
                bot.reply_to(message, "❌ 无效的用户ID格式。")
                return
            
            # 检查当前用户是否有管理员权限
            if not is_admin(user_id):
                bot.reply_to(message, "❌ 您没有管理员权限，无法添加用户到白名单。")
                return
            
            # 这里需要获取目标用户的username，但Telegram Bot API无法直接获取
            # 所以这里只是示例，实际使用时需要管理员手动输入username
            bot.reply_to(message, f"📝 请手动输入要添加到白名单的用户名，或使用管理员菜单添加用户。")
        except ValueError:
            bot.reply_to(message, "❌ 无效的用户ID格式。")
    
    else:
        # 未知参数
        bot.reply_to(message, f"❓ 未知的start参数: {start_param}")

@bot.message_handler(commands=['help'])
def send_help(message):
    """处理/help命令"""
    user_id = message.from_user.id
    username = message.from_user.username or message.from_user.first_name
    
    if not username:
        bot.reply_to(message, "❌ 抱歉，您的Telegram账号没有设置用户名，无法使用此机器人。")
        return
    
    if not is_user_authorized(username):
        bot.reply_to(message, "❌ 抱歉，您没有使用此机器人的权限。请联系管理员添加您到白名单。")
        return
    
    help_text = "❓ 使用帮助\n\n"
    help_text += "📋 主要功能：\n"
    help_text += "• /start - 启动机器人\n"
    help_text += "• /help - 显示帮助信息\n"
    help_text += "• /stats - 查看系统状态\n\n"
    help_text += "🔧 操作说明：\n"
    help_text += "1. 点击「查看监控列表」查看当前监控的账户\n"
    help_text += "2. 点击「添加监控账户」添加新的Twitter账户\n"
    help_text += "3. 点击「移除监控账户」删除不需要的监控\n"
    help_text += "4. 点击「搜索账户」查找特定账户\n\n"
    help_text += "💡 提示：\n"
    help_text += "• 支持通过用户名(@username)或Twitter ID添加账户\n"
    help_text += "• 每个API密钥最多可监控50个账户\n"
    help_text += "• 移除账户后，该账户的所有推文将不再被监控"
    
    markup = InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton("⬅️ 返回主菜单", callback_data="main_menu"))
    
    bot.reply_to(message, help_text, reply_markup=markup)

@bot.message_handler(commands=['stats'])
def send_stats(message):
    """处理/stats命令"""
    user_id = message.from_user.id
    username = message.from_user.username or message.from_user.first_name
    
    if not username:
        bot.reply_to(message, "❌ 抱歉，您的Telegram账号没有设置用户名，无法使用此机器人。")
        return
    
    if not is_user_authorized(username):
        bot.reply_to(message, "❌ 抱歉，您没有使用此机器人的权限。请联系管理员添加您到白名单。")
        return
    
    stats_text = get_system_stats()
    
    markup = InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton("⬅️ 返回主菜单", callback_data="main_menu"))
    
    bot.reply_to(message, stats_text, reply_markup=markup)

@bot.message_handler(commands=['admins'])
def show_admins(message):
    """处理/admins命令"""
    user_id = message.from_user.id
    username = message.from_user.username or message.from_user.first_name
    
    if not is_admin(user_id):
        bot.reply_to(message, "❌ 抱歉，您没有管理员权限。")
        return
    
    all_admin_ids = get_all_admin_ids()
    
    admin_text = f"👑 管理员列表\n\n"
    admin_text += f"📊 管理员总数: {len(all_admin_ids)}\n\n"
    admin_text += f"🔧 固定管理员:\n"
    
    for admin_id in ADMIN_IDS:
        admin_text += f"• {admin_id}\n"
    
    if DYNAMIC_ADMIN_IDS:
        admin_text += f"\n🔄 动态管理员:\n"
        for admin_id in DYNAMIC_ADMIN_IDS:
            admin_text += f"• {admin_id}\n"
    else:
        admin_text += f"\n🔄 动态管理员: 无\n"
    
    admin_text += f"\n📝 当前用户ID: {user_id}"
    admin_text += f"\n\n🔑 设置管理员命令:"
    admin_text += f"\n• /start admin1234567890 - 设置管理员"
    
    bot.reply_to(message, admin_text)

@bot.callback_query_handler(func=lambda call: True)
def handle_callback_query(call):
    """处理回调查询"""
    user_id = call.from_user.id
    username = call.from_user.username or call.from_user.first_name
    data = call.data
    
    logger.info(f"用户 {username}({user_id}) 点击了: {data}")
    
    # 检查用户权限（除了管理员菜单相关功能）
    if not data.startswith("admin_") and not data == "admin_menu":
        if not username:
            bot.answer_callback_query(call.id, "❌ 您的Telegram账号没有设置用户名")
            return
        
        if not is_user_authorized(username):
            bot.answer_callback_query(call.id, "❌ 您没有使用此机器人的权限")
            return
    
    try:
        if data == "main_menu":
            markup = create_main_menu(user_id)
            bot.edit_message_text(
                "请选择操作：",
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                reply_markup=markup
            )
        
        elif data == "view_accounts":
            success, accounts, error_msg = utrack_api.get_tracked_accounts()
            
            if not success:
                error_text = f"❌ 获取监控列表失败: {error_msg}"
                markup = InlineKeyboardMarkup()
                markup.add(InlineKeyboardButton("⬅️ 返回主菜单", callback_data="main_menu"))
                bot.edit_message_text(
                    error_text,
                    chat_id=call.message.chat.id,
                    message_id=call.message.message_id,
                    reply_markup=markup
                )
                return
            
            accounts_text = format_account_list(accounts)
            markup = InlineKeyboardMarkup()
            markup.add(InlineKeyboardButton("⬅️ 返回主菜单", callback_data="main_menu"))
            
            bot.edit_message_text(
                accounts_text,
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                reply_markup=markup
            )
        
        elif data == "add_account":
            set_user_state(user_id, "waiting_for_account")
            markup = InlineKeyboardMarkup()
            markup.add(InlineKeyboardButton("⬅️ 取消", callback_data="main_menu"))
            
            bot.edit_message_text(
                "➕ 添加监控账户\n\n"
                "请输入Twitter用户名或ID：\n"
                "• 用户名格式：@username 或 username\n"
                "• ID格式：数字ID\n\n"
                "例如：@elonmusk 或 44196397",
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                reply_markup=markup
            )
        
        elif data == "remove_account":
            success, accounts, error_msg = utrack_api.get_tracked_accounts()
            
            if not success:
                error_text = f"❌ 获取账户列表失败: {error_msg}"
                markup = InlineKeyboardMarkup()
                markup.add(InlineKeyboardButton("⬅️ 返回主菜单", callback_data="main_menu"))
                bot.edit_message_text(
                    error_text,
                    chat_id=call.message.chat.id,
                    message_id=call.message.message_id,
                    reply_markup=markup
                )
                return
            
            if not accounts:
                markup = InlineKeyboardMarkup()
                markup.add(InlineKeyboardButton("⬅️ 返回主菜单", callback_data="main_menu"))
                bot.edit_message_text(
                    "📋 当前没有监控任何账户",
                    chat_id=call.message.chat.id,
                    message_id=call.message.message_id,
                    reply_markup=markup
                )
                return
            
            # 创建账户选择按钮
            markup = InlineKeyboardMarkup(row_width=1)
            for account in accounts:
                username = account.get('twitterUsername', 'Unknown')
                twitter_id = account.get('twitterId', 'Unknown')
                callback_data = f"remove_{twitter_id}"
                markup.add(InlineKeyboardButton(f"@{username}", callback_data=callback_data))
            
            markup.add(InlineKeyboardButton("⬅️ 返回主菜单", callback_data="main_menu"))
            
            bot.edit_message_text(
                "❌ 选择要移除的监控账户：",
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                reply_markup=markup
            )
        
        elif data == "search_account":
            set_user_state(user_id, "waiting_for_search")
            markup = InlineKeyboardMarkup()
            markup.add(InlineKeyboardButton("⬅️ 取消", callback_data="main_menu"))
            
            bot.edit_message_text(
                "🔍 搜索账户\n\n"
                "请输入要搜索的Twitter用户名或ID：",
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                reply_markup=markup
            )
        
        elif data == "system_stats":
            stats_text = get_system_stats()
            markup = InlineKeyboardMarkup()
            markup.add(InlineKeyboardButton("⬅️ 返回主菜单", callback_data="main_menu"))
            
            bot.edit_message_text(
                stats_text,
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                reply_markup=markup
            )
        
        elif data == "help":
            help_text = "❓ 使用帮助\n\n"
            help_text += "📋 主要功能：\n"
            help_text += "• 查看监控列表 - 显示当前监控的所有Twitter账户\n"
            help_text += "• 添加监控账户 - 添加新的Twitter账户到监控列表\n"
            help_text += "• 移除监控账户 - 从监控列表中移除账户\n"
            help_text += "• 搜索账户 - 查找特定账户信息\n"
            help_text += "• 系统状态 - 查看系统运行状态\n\n"
            help_text += "💡 使用提示：\n"
            help_text += "• 支持用户名(@username)和Twitter ID两种格式\n"
            help_text += "• 每个API密钥最多监控50个账户\n"
            help_text += "• 移除账户后不再接收该账户的推文更新"
            
            markup = InlineKeyboardMarkup()
            markup.add(InlineKeyboardButton("⬅️ 返回主菜单", callback_data="main_menu"))
            
            bot.edit_message_text(
                help_text,
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                reply_markup=markup
            )
        
        elif data == "admin_menu":
            if not is_admin(user_id):
                bot.answer_callback_query(call.id, "❌ 权限不足")
                return
            
            markup = create_admin_menu()
            bot.edit_message_text(
                "⚙️ 管理员菜单\n\n请选择操作：",
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                reply_markup=markup
            )
        
        elif data == "admin_add_whitelist":
            if not is_admin(user_id):
                bot.answer_callback_query(call.id, "❌ 权限不足")
                return
            
            set_user_state(user_id, "waiting_for_whitelist_add")
            markup = InlineKeyboardMarkup()
            markup.add(InlineKeyboardButton("⬅️ 取消", callback_data="admin_menu"))
            
            bot.edit_message_text(
                "➕ 添加白名单用户\n\n"
                "请输入要添加到白名单的Telegram用户名：\n"
                "格式：username（不需要@符号）",
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                reply_markup=markup
            )
        
        elif data == "admin_remove_whitelist":
            if not is_admin(user_id):
                bot.answer_callback_query(call.id, "❌ 权限不足")
                return
            
            set_user_state(user_id, "waiting_for_whitelist_remove")
            markup = InlineKeyboardMarkup()
            markup.add(InlineKeyboardButton("⬅️ 取消", callback_data="admin_menu"))
            
            bot.edit_message_text(
                "➖ 删除白名单用户\n\n"
                "请输入要从白名单中删除的Telegram用户名：\n"
                "格式：username（不需要@符号）",
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                reply_markup=markup
            )
        
        elif data == "admin_list_whitelist":
            if not is_admin(user_id):
                bot.answer_callback_query(call.id, "❌ 权限不足")
                return
            
            whitelist_users = get_whitelist_users()
            
            if not whitelist_users:
                result_text = "📋 白名单用户列表\n\n当前白名单为空"
            else:
                result_text = "📋 白名单用户列表\n\n"
                for i, username in enumerate(whitelist_users, 1):
                    result_text += f"{i}. @{username}\n"
            
            markup = InlineKeyboardMarkup()
            markup.add(InlineKeyboardButton("⬅️ 返回管理员菜单", callback_data="admin_menu"))
            
            bot.edit_message_text(
                result_text,
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                reply_markup=markup
            )
        
        elif data == "admin_stats":
            if not is_admin(user_id):
                bot.answer_callback_query(call.id, "❌ 权限不足")
                return
            
            stats_text = get_system_stats()
            markup = InlineKeyboardMarkup()
            markup.add(InlineKeyboardButton("⬅️ 返回管理员菜单", callback_data="admin_menu"))
            
            bot.edit_message_text(
                stats_text,
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                reply_markup=markup
            )
        
        elif data == "admin_all_data":
            if not is_admin(user_id):
                bot.answer_callback_query(call.id, "❌ 权限不足")
                return
            
            all_data = get_all_twitter_monitoring_data()
            
            if not all_data:
                result_text = "📋 所有监控数据\n\n当前没有监控任何Twitter账户"
            else:
                result_text = "📋 所有监控数据\n\n"
                for username, data in all_data.items():
                    result_text += f"👤 @{username}\n"
                    result_text += f"   ID: {data['id']}\n"
                    result_text += f"   添加时间: {data['created_at']}\n\n"
            
            markup = InlineKeyboardMarkup()
            markup.add(InlineKeyboardButton("⬅️ 返回管理员菜单", callback_data="admin_menu"))
            
            bot.edit_message_text(
                result_text,
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                reply_markup=markup
            )
        
        elif data == "admin_clear_all":
            if not is_admin(user_id):
                bot.answer_callback_query(call.id, "❌ 权限不足")
                return
            
            markup = InlineKeyboardMarkup()
            markup.add(
                InlineKeyboardButton("✅ 确认清空", callback_data="confirm_clear_all"),
                InlineKeyboardButton("❌ 取消", callback_data="admin_menu")
            )
            
            bot.edit_message_text(
                "⚠️ 确认清空所有数据\n\n"
                "此操作将删除所有监控的Twitter账户！\n"
                "此操作不可撤销！",
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                reply_markup=markup
            )
        
        elif data == "confirm_clear_all":
            if not is_admin(user_id):
                bot.answer_callback_query(call.id, "❌ 权限不足")
                return
            
            success = clear_all_data()
            
            if success:
                result_text = "✅ 成功清空所有数据"
            else:
                result_text = "❌ 清空数据失败"
            
            markup = InlineKeyboardMarkup()
            markup.add(InlineKeyboardButton("⬅️ 返回管理员菜单", callback_data="admin_menu"))
            
            bot.edit_message_text(
                result_text,
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                reply_markup=markup
            )
        
        elif data == "admin_list_admins":
            if not is_admin(user_id):
                bot.answer_callback_query(call.id, "❌ 权限不足")
                return
            
            all_admin_ids = get_all_admin_ids()
            
            admin_text = f"👑 管理员列表\n\n"
            admin_text += f"📊 管理员总数: {len(all_admin_ids)}\n\n"
            admin_text += f"🔧 固定管理员:\n"
            for admin_id in ADMIN_IDS:
                admin_text += f"• {admin_id}\n"
            
            if DYNAMIC_ADMIN_IDS:
                admin_text += f"\n🔄 动态管理员:\n"
                for admin_id in DYNAMIC_ADMIN_IDS:
                    admin_text += f"• {admin_id}\n"
            else:
                admin_text += f"\n🔄 动态管理员: 无\n"
            
            admin_text += f"\n📝 当前用户ID: {user_id}"
            
            markup = InlineKeyboardMarkup()
            markup.add(InlineKeyboardButton("⬅️ 返回管理员菜单", callback_data="admin_menu"))
            
            bot.edit_message_text(
                admin_text,
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                reply_markup=markup
            )
        
        elif data == "refresh_data":
            if not is_admin(user_id):
                bot.answer_callback_query(call.id, "❌ 权限不足")
                return
            
            # 刷新数据（重新获取监控账户列表）
            success, accounts, error_msg = utrack_api.get_tracked_accounts()
            
            if success:
                result_text = f"✅ 数据刷新成功\n\n当前监控 {len(accounts)} 个账户"
            else:
                result_text = f"❌ 数据刷新失败: {error_msg}"
            
            markup = InlineKeyboardMarkup()
            markup.add(InlineKeyboardButton("⬅️ 返回管理员菜单", callback_data="admin_menu"))
            
            bot.edit_message_text(
                result_text,
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                reply_markup=markup
            )
        
        elif data.startswith("remove_"):
            twitter_id = data.replace("remove_", "")
            
            # 确认移除
            set_user_state(user_id, "confirm_remove", {"twitter_id": twitter_id})
            
            markup = InlineKeyboardMarkup()
            markup.add(
                InlineKeyboardButton("✅ 确认移除", callback_data=f"confirm_remove_{twitter_id}"),
                InlineKeyboardButton("❌ 取消", callback_data="main_menu")
            )
            
            bot.edit_message_text(
                f"⚠️ 确认移除Twitter ID为 {twitter_id} 的账户？\n\n"
                "此操作不可撤销！",
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                reply_markup=markup
            )
        
        elif data.startswith("confirm_remove_"):
            twitter_id = data.replace("confirm_remove_", "")
            
            success, message, error_msg = utrack_api.remove_tracked_account(twitter_id, "id")
            
            if success:
                result_text = f"✅ 成功移除Twitter ID {twitter_id}\n\n{message}"
            else:
                result_text = f"❌ 移除失败: {error_msg}"
            
            markup = InlineKeyboardMarkup()
            markup.add(InlineKeyboardButton("⬅️ 返回主菜单", callback_data="main_menu"))
            
            bot.edit_message_text(
                result_text,
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                reply_markup=markup
            )
        
        else:
            bot.answer_callback_query(call.id, "未知操作")
    
    except Exception as e:
        logger.error(f"处理回调查询时出错: {e}")
        bot.answer_callback_query(call.id, "操作失败，请重试")

@bot.message_handler(func=lambda message: True)
def handle_text_message(message):
    """处理文本消息"""
    user_id = message.from_user.id
    username = message.from_user.username or message.from_user.first_name
    text = message.text.strip()
    
    # 检查用户权限
    if not username:
        bot.reply_to(message, "❌ 抱歉，您的Telegram账号没有设置用户名，无法使用此机器人。")
        return
    
    user_state = get_user_state(user_id)
    
    # 如果是管理员功能，检查管理员权限
    if user_state and user_state.state in ["waiting_for_whitelist_add", "waiting_for_whitelist_remove"]:
        if not is_admin(user_id):
            bot.reply_to(message, "❌ 您没有管理员权限。")
            clear_user_state(user_id)
            return
    # 其他功能检查白名单权限
    elif not is_user_authorized(username):
        bot.reply_to(message, "❌ 抱歉，您没有使用此机器人的权限。请联系管理员添加您到白名单。")
        return
    
    if not user_state:
        # 没有状态，发送主菜单
        markup = create_main_menu(user_id)
        bot.reply_to(message, "请选择操作：", reply_markup=markup)
        return
    
    try:
        if user_state.state == "waiting_for_account":
            # 处理添加账户
            if not text:
                bot.reply_to(message, "❌ 请输入有效的Twitter用户名或ID")
                return
            
            # 清理输入
            account_input = text.lstrip('@').strip()
            
            # 判断是用户名还是ID
            if account_input.isdigit():
                # 是数字ID
                identifier_type = "id"
                if not utrack_api.validate_twitter_id(account_input):
                    bot.reply_to(message, "❌ 无效的Twitter ID格式")
                    return
            else:
                # 是用户名
                identifier_type = "username"
                if not utrack_api.validate_twitter_username(account_input):
                    bot.reply_to(message, "❌ 无效的Twitter用户名格式")
                    return
            
            # 添加账户
            success, account_data, error_msg = utrack_api.add_tracked_account(account_input, identifier_type)
            
            if success:
                username = account_data.get('twitterUsername', 'Unknown')
                twitter_id = account_data.get('twitterId', 'Unknown')
                created_at = account_data.get('createdAt', 'Unknown')
                
                result_text = f"✅ 成功添加监控账户！\n\n"
                result_text += f"👤 用户名: @{username}\n"
                result_text += f"🆔 Twitter ID: {twitter_id}\n"
                result_text += f"📅 添加时间: {created_at}\n\n"
                result_text += f"🎉 现在开始监控该账户的推文更新"
            else:
                result_text = f"❌ 添加失败: {error_msg}"
            
            clear_user_state(user_id)
            markup = InlineKeyboardMarkup()
            markup.add(InlineKeyboardButton("⬅️ 返回主菜单", callback_data="main_menu"))
            
            bot.reply_to(message, result_text, reply_markup=markup)
        
        elif user_state.state == "waiting_for_search":
            # 处理搜索账户
            if not text:
                bot.reply_to(message, "❌ 请输入要搜索的Twitter用户名或ID")
                return
            
            # 清理输入
            search_input = text.lstrip('@').strip()
            
            # 获取所有监控账户
            success, accounts, error_msg = utrack_api.get_tracked_accounts()
            
            if not success:
                bot.reply_to(message, f"❌ 获取账户列表失败: {error_msg}")
                clear_user_state(user_id)
                return
            
            # 搜索匹配的账户
            matched_accounts = []
            for account in accounts:
                username = account.get('twitterUsername', '').lower()
                twitter_id = account.get('twitterId', '')
                
                if (search_input.lower() in username or 
                    search_input == twitter_id):
                    matched_accounts.append(account)
            
            if matched_accounts:
                result_text = "🔍 搜索结果：\n\n"
                for account in matched_accounts:
                    username = account.get('twitterUsername', 'Unknown')
                    twitter_id = account.get('twitterId', 'Unknown')
                    created_at = account.get('createdAt', 'Unknown')
                    
                    result_text += f"👤 @{username}\n"
                    result_text += f"🆔 ID: {twitter_id}\n"
                    result_text += f"📅 添加时间: {created_at}\n\n"
            else:
                result_text = f"🔍 未找到匹配的账户: {search_input}"
            
            clear_user_state(user_id)
            markup = InlineKeyboardMarkup()
            markup.add(InlineKeyboardButton("⬅️ 返回主菜单", callback_data="main_menu"))
            
            bot.reply_to(message, result_text, reply_markup=markup)
        
        elif user_state.state == "waiting_for_whitelist_add":
            # 处理添加白名单用户
            if not text:
                bot.reply_to(message, "❌ 请输入有效的用户名")
                return
            
            # 清理输入
            target_username = text.lstrip('@').strip()
            
            if add_whitelist_user(target_username):
                result_text = f"✅ 成功添加用户 @{target_username} 到白名单"
            else:
                result_text = f"❌ 添加用户 @{target_username} 到白名单失败"
            
            clear_user_state(user_id)
            markup = InlineKeyboardMarkup()
            markup.add(InlineKeyboardButton("⬅️ 返回管理员菜单", callback_data="admin_menu"))
            bot.reply_to(message, result_text, reply_markup=markup)
        
        elif user_state.state == "waiting_for_whitelist_remove":
            # 处理删除白名单用户
            if not text:
                bot.reply_to(message, "❌ 请输入有效的用户名")
                return
            
            # 清理输入
            target_username = text.lstrip('@').strip()
            
            if remove_whitelist_user(target_username):
                result_text = f"✅ 成功从白名单中删除用户 @{target_username}"
            else:
                result_text = f"❌ 删除用户 @{target_username} 失败"
            
            clear_user_state(user_id)
            markup = InlineKeyboardMarkup()
            markup.add(InlineKeyboardButton("⬅️ 返回管理员菜单", callback_data="admin_menu"))
            bot.reply_to(message, result_text, reply_markup=markup)
        
        else:
            # 未知状态
            clear_user_state(user_id)
            markup = create_main_menu(user_id)
            bot.reply_to(message, "请选择操作：", reply_markup=markup)
    
    except Exception as e:
        logger.error(f"处理文本消息时出错: {e}")
        clear_user_state(user_id)
        bot.reply_to(message, "❌ 处理消息时出错，请重试")

def check_configuration():
    """检查配置"""
    logger.info("检查配置...")
    
    if TELEGRAM_BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
        logger.error("请设置有效的TELEGRAM_BOT_TOKEN")
        return False
    
    if UTRACK_API_KEY == "78tCbNuZmZ2Rxi5C2xcUN8MQYqsihSBf":
        logger.warning("使用默认API密钥，建议设置自己的UTRACK_API_KEY")
    
    # 测试Redis连接
    try:
        redis_client.ping()
        logger.info("Redis连接正常")
    except Exception as e:
        logger.error(f"Redis连接失败: {e}")
        return False
    
    # 测试API连接
    success, accounts, error_msg = utrack_api.get_tracked_accounts()
    if not success:
        logger.error(f"utrack API连接失败: {error_msg}")
        return False
    
    logger.info("配置检查完成")
    return True

def main():
    """主函数"""
    logger.info("启动Twitter监控机器人...")
    
    if not check_configuration():
        logger.error("配置检查失败，退出程序")
        return
    
    # 初始化默认管理员到白名单
    try:
        init_default_admins_to_whitelist()
    except Exception as e:
        logger.error(f"初始化默认管理员白名单失败: {e}")
    
    logger.info("机器人启动成功，开始轮询...")
    
    try:
        bot.infinity_polling(
            timeout=BOT_TIMEOUT,
            long_polling_timeout=BOT_LONG_POLLING_TIMEOUT,
            interval=BOT_INTERVAL
        )
    except KeyboardInterrupt:
        logger.info("收到中断信号，正在关闭机器人...")
    except Exception as e:
        logger.error(f"机器人运行出错: {e}")
    finally:
        logger.info("机器人已关闭")

if __name__ == "__main__":
    main() 