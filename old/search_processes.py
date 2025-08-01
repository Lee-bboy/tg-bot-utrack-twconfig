#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
查找所有机器人相关进程
"""

import os
import subprocess
import psutil

def find_processes():
    """查找所有相关进程"""
    print("🔍 查找所有机器人相关进程...")
    print("=" * 50)
    
    # 查找包含特定关键词的进程
    keywords = [
        'fix_and_start.py',
        'twitter_monitor_bot.py',
        'python3',
        'bot',
        'telegram'
    ]
    
    found_processes = []
    
    for proc in psutil.process_iter(['pid', 'name', 'cmdline', 'username']):
        try:
            # 检查进程名
            if any(keyword.lower() in proc.info['name'].lower() for keyword in keywords):
                found_processes.append(proc.info)
                continue
            
            # 检查命令行
            if proc.info['cmdline']:
                cmdline = ' '.join(proc.info['cmdline'])
                if any(keyword.lower() in cmdline.lower() for keyword in keywords):
                    found_processes.append(proc.info)
                    
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            pass
    
    if found_processes:
        print("📋 找到相关进程:")
        print("-" * 50)
        for proc in found_processes:
            print(f"PID: {proc['pid']}")
            print(f"用户: {proc['username']}")
            print(f"进程名: {proc['name']}")
            if proc['cmdline']:
                print(f"命令行: {' '.join(proc['cmdline'])}")
            print("-" * 30)
    else:
        print("✅ 没有找到相关进程")
    
    return found_processes

def check_screen_sessions():
    """检查screen会话"""
    print("\n🖥️  检查Screen会话...")
    try:
        result = subprocess.run(['screen', '-ls'], capture_output=True, text=True)
        if result.returncode == 0:
            print(result.stdout)
        else:
            print("没有找到screen会话")
    except FileNotFoundError:
        print("screen命令不存在")

def check_tmux_sessions():
    """检查tmux会话"""
    print("\n🖥️  检查Tmux会话...")
    try:
        result = subprocess.run(['tmux', 'list-sessions'], capture_output=True, text=True)
        if result.returncode == 0:
            print(result.stdout)
        else:
            print("没有找到tmux会话")
    except FileNotFoundError:
        print("tmux命令不存在")

def check_lock_files():
    """检查锁文件"""
    print("\n🔒 检查锁文件...")
    lock_files = ['bot.lock', '*.pid', '*.lock']
    for pattern in lock_files:
        try:
            result = subprocess.run(['ls', '-la', pattern], capture_output=True, text=True)
            if result.returncode == 0:
                print(f"找到锁文件: {pattern}")
                print(result.stdout)
        except:
            pass

def kill_processes(processes):
    """停止进程"""
    if not processes:
        print("没有进程需要停止")
        return
    
    print(f"\n🛑 停止 {len(processes)} 个进程...")
    
    for proc in processes:
        try:
            pid = proc['pid']
            print(f"停止进程 {pid}...")
            
            # 尝试正常停止
            os.kill(pid, 15)  # SIGTERM
            
            # 等待进程结束
            import time
            time.sleep(2)
            
            # 检查进程是否还在运行
            try:
                os.kill(pid, 0)  # 检查进程是否存在
                print(f"进程 {pid} 仍在运行，强制停止...")
                os.kill(pid, 9)  # SIGKILL
            except OSError:
                print(f"✅ 进程 {pid} 已停止")
                
        except Exception as e:
            print(f"❌ 停止进程 {pid} 失败: {e}")

def main():
    """主函数"""
    # 查找进程
    processes = find_processes()
    
    # 检查会话
    check_screen_sessions()
    check_tmux_sessions()
    check_lock_files()
    
    # 询问是否停止进程
    if processes:
        print(f"\n发现 {len(processes)} 个相关进程")
        response = input("是否停止这些进程? (y/N): ")
        if response.lower() in ['y', 'yes']:
            kill_processes(processes)
        else:
            print("未停止进程")
    
    print("\n🎉 检查完成！")

if __name__ == "__main__":
    main() 