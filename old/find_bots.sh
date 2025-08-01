#!/bin/bash
echo "🔍 查找所有机器人相关进程..."
echo "=================================="

echo ""
echo "1. 所有Python进程:"
ps aux | grep python3 | grep -v grep || echo "没有找到Python进程"

echo ""
echo "2. 包含bot的进程:"
ps aux | grep -i bot | grep -v grep || echo "没有找到bot相关进程"

echo ""
echo "3. 机器人相关文件进程:"
ps aux | grep -E "(fix_and_start|twitter_monitor_bot)" | grep -v grep || echo "没有找到机器人文件进程"

echo ""
echo "4. nohup启动的进程:"
ps aux | grep nohup | grep -v grep || echo "没有找到nohup进程"

echo ""
echo "5. 当前用户的所有进程:"
ps aux | grep $(whoami) | grep python || echo "没有找到当前用户的Python进程"

echo ""
echo "6. Screen会话:"
screen -ls 2>/dev/null || echo "没有找到screen会话"

echo ""
echo "7. Tmux会话:"
tmux list-sessions 2>/dev/null || echo "没有找到tmux会话"

echo ""
echo "8. 后台任务:"
jobs || echo "没有后台任务"

echo ""
echo "9. 锁文件:"
ls -la *.lock *.pid 2>/dev/null || echo "没有找到锁文件"

echo ""
echo "=================================="
echo "如果看到相关进程，请使用以下命令停止:"
echo "pkill -f fix_and_start.py"
echo "pkill -f twitter_monitor_bot.py"
echo "pkill -9 -f fix_and_start.py  # 强制停止"
echo "pkill -9 -f twitter_monitor_bot.py  # 强制停止" 