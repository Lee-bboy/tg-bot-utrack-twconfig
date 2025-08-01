#!/bin/bash

# Twitter监控Telegram机器人启动脚本

echo "🤖 启动Twitter监控Telegram机器人..."

# 检查Python环境
if ! command -v python3 &> /dev/null; then
    echo "❌ 错误: 未找到Python3，请先安装Python3"
    exit 1
fi

# 检查依赖文件
if [ ! -f "requirements.txt" ]; then
    echo "❌ 错误: 未找到requirements.txt文件"
    exit 1
fi

# 检查配置文件
if [ ! -f ".env" ]; then
    echo "⚠️  警告: 未找到.env文件，请复制env_example.txt为.env并配置"
    echo "cp env_example.txt .env"
    exit 1
fi

# 安装依赖
echo "📦 安装Python依赖..."
pip3 install -r requirements.txt

# 检查主程序文件
if [ ! -f "utrack_monitor_bot.py" ]; then
    echo "❌ 错误: 未找到utrack_monitor_bot.py文件"
    exit 1
fi

# 启动机器人
echo "🚀 启动机器人..."
python3 utrack_monitor_bot.py 