#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
配置文件
"""

import os
import json
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# Telegram Bot配置
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")

# utrack API配置
UTRACK_API_KEY = os.getenv("UTRACK_API_KEY", "78tCbNuZmZ2Rxi5C2xcUN8MQYqsihSBf")
UTRACK_BASE_URL = "https://www.utrack.club/api"

# Redis配置
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
REDIS_DB = int(os.getenv("REDIS_DB", "0"))
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", None)

# 功能限制配置
MAX_TWITTER_USERS_PER_USER = int(os.getenv("MAX_TWITTER_USERS_PER_USER", "50"))
MAX_TELEGRAM_USERS_PER_TWITTER = int(os.getenv("MAX_TELEGRAM_USERS_PER_TWITTER", "1000"))

# 机器人运行配置
BOT_TIMEOUT = int(os.getenv("BOT_TIMEOUT", "30"))
BOT_LONG_POLLING_TIMEOUT = int(os.getenv("BOT_LONG_POLLING_TIMEOUT", "5"))
BOT_INTERVAL = int(os.getenv("BOT_INTERVAL", "2"))

# 日志配置
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
LOG_FILE = os.getenv("LOG_FILE", "utrack_monitor_bot.log")

# 管理员配置
admin_ids_str = os.getenv("ADMIN_IDS", "7033600780,8126651173")
ADMIN_IDS = [int(admin_id.strip()) for admin_id in admin_ids_str.split(",") if admin_id.strip()]

# 动态管理员集合（运行时添加的管理员）
DYNAMIC_ADMIN_IDS = set()

# Redis键名常量
WHITELIST_KEY = "utrack_monitor:whitelist" 