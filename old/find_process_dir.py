#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
查找进程的执行目录
"""

import os
import subprocess
import sys

def find_process_directory(pid):
    """查找进程的执行目录"""
    print(f"🔍 查找进程 {pid} 的执行目录...")
    print("=" * 50)
    
    try:
        # 方法1: 使用pwdx
        print("1. 使用pwdx命令:")
        try:
            result = subprocess.run(['pwdx', str(pid)], capture_output=True, text=True)
            if result.returncode == 0:
                print(f"   工作目录: {result.stdout.strip()}")
            else:
                print(f"   ❌ pwdx失败: {result.stderr}")
        except FileNotFoundError:
            print("   ❌ pwdx命令不存在")
        
        # 方法2: 使用ps命令
        print("\n2. 使用ps命令:")
        try:
            result = subprocess.run(['ps', '-p', str(pid), '-o', 'pid,ppid,cmd,wd'], 
                                  capture_output=True, text=True)
            if result.returncode == 0:
                print(f"   进程信息:\n{result.stdout}")
            else:
                print(f"   ❌ ps失败: {result.stderr}")
        except FileNotFoundError:
            print("   ❌ ps命令不存在")
        
        # 方法3: 通过/proc文件系统
        print("\n3. 通过/proc文件系统:")
        cwd_path = f"/proc/{pid}/cwd"
        if os.path.exists(cwd_path):
            try:
                cwd = os.readlink(cwd_path)
                print(f"   工作目录: {cwd}")
            except Exception as e:
                print(f"   ❌ 读取工作目录失败: {e}")
        else:
            print(f"   ❌ 进程 {pid} 不存在")
        
        # 方法4: 查看命令行
        print("\n4. 查看完整命令行:")
        cmdline_path = f"/proc/{pid}/cmdline"
        if os.path.exists(cmdline_path):
            try:
                with open(cmdline_path, 'r') as f:
                    cmdline = f.read().replace('\0', ' ')
                print(f"   命令行: {cmdline}")
            except Exception as e:
                print(f"   ❌ 读取命令行失败: {e}")
        else:
            print(f"   ❌ 进程 {pid} 不存在")
        
        # 方法5: 查看环境变量
        print("\n5. 查看环境变量:")
        environ_path = f"/proc/{pid}/environ"
        if os.path.exists(environ_path):
            try:
                with open(environ_path, 'r') as f:
                    environ = f.read()
                env_vars = environ.split('\0')
                pwd_var = [var for var in env_vars if var.startswith('PWD=')]
                if pwd_var:
                    print(f"   环境变量PWD: {pwd_var[0]}")
                else:
                    print("   没有找到PWD环境变量")
            except Exception as e:
                print(f"   ❌ 读取环境变量失败: {e}")
        else:
            print(f"   ❌ 进程 {pid} 不存在")
        
        # 方法6: 使用lsof
        print("\n6. 使用lsof命令:")
        try:
            result = subprocess.run(['lsof', '-p', str(pid)], capture_output=True, text=True)
            if result.returncode == 0:
                lines = result.stdout.split('\n')
                for line in lines:
                    if 'cwd' in line:
                        print(f"   当前工作目录: {line}")
                        break
            else:
                print(f"   ❌ lsof失败: {result.stderr}")
        except FileNotFoundError:
            print("   ❌ lsof命令不存在")
        
        return True
        
    except Exception as e:
        print(f"❌ 查找进程目录时出错: {e}")
        return False

def main():
    """主函数"""
    if len(sys.argv) != 2:
        print("使用方法: python3 find_process_dir.py <进程ID>")
        print("示例: python3 find_process_dir.py 1605225")
        return
    
    pid = sys.argv[1]
    
    if not pid.isdigit():
        print("❌ 进程ID必须是数字")
        return
    
    find_process_directory(pid)

if __name__ == "__main__":
    main() 