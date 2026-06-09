#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Windows 快速启动脚本
自动检测环境、安装依赖、运行工具
"""

import os
import sys
import subprocess
import json
from pathlib import Path


def run_command(cmd, shell=False, capture=False):
    """运行命令"""
    try:
        if capture:
            result = subprocess.run(
                cmd,
                shell=shell,
                capture_output=True,
                text=True,
                timeout=30
            )
            return result.returncode == 0, result.stdout + result.stderr
        else:
            result = subprocess.run(cmd, shell=shell, timeout=30)
            return result.returncode == 0, ""
    except Exception as e:
        return False, str(e)


def check_python():
    """检查 Python 安装"""
    print("🔍 检查 Python 环境...")
    success, output = run_command([sys.executable, "--version"], capture=True)
    if success:
        print(f"✓ Python 已安装: {output.strip()}")
        return True
    print("✗ Python 未安装或不在 PATH")
    return False


def check_vchat():
    """检查 vchat 安装"""
    print("🔍 检查 vchat CLI...")
    success, output = run_command([sys.executable, "-m", "vchat", "--version"], capture=True)
    if success:
        print(f"✓ vchat 已安装")
        return True
    print("✗ vchat 未安装")
    return False


def check_whisper():
    """检查 Whisper 安装"""
    print("🔍 检查 Whisper...")
    success, output = run_command([sys.executable, "-c", "import whisper"], capture=True)
    if success:
        print("✓ Whisper 已安装")
        return True
    print("✗ Whisper 未安装")
    return False


def check_wechat():
    """检查微信是否在运行"""
    print("🔍 检查微信进程...")
    if sys.platform == "win32":
        success, output = run_command("tasklist | findstr WeChat", shell=True, capture=True)
        if success and "WeChat" in output:
            print("✓ 微信正在运行")
            return True
    print("⚠ 微信未运行（如果脚本需要读取微信数据，请先打开微信）")
    return False


def install_dependencies():
    """安装依赖"""
    print("\n📦 安装 Python 依赖...")

    packages = [
        "openai-whisper",
        "requests",
        "pydantic"
    ]

    for package in packages:
        print(f"  安装 {package}...")
        success, output = run_command(
            [sys.executable, "-m", "pip", "install", package],
            capture=True
        )
        if success:
            print(f"  ✓ {package} 安装成功")
        else:
            print(f"  ✗ {package} 安装失败: {output[:200]}")
            return False

    return True


def list_groups():
    """列出微信群"""
    print("\n📋 扫描微信群...")
    success, output = run_command(
        [sys.executable, "-m", "vchat", "groups", "list"],
        capture=True
    )
    if success:
        print("📱 可用的微信群:")
        for line in output.split('\n')[:10]:
            if line.strip():
                print(f"  • {line.strip()}")
        return True
    print("⚠ 无法列出群列表")
    return False


def run_report(group_name, days=1, export_formats=None):
    """运行报告"""
    print(f"\n📊 生成报告...")

    if export_formats is None:
        export_formats = ['json', 'csv', 'md']

    cmd = [
        sys.executable,
        "wechat_direct.py",
        "--group", group_name,
        "--days", str(days)
    ]

    output_file = f"report_{group_name}_{days}day"

    if 'json' in export_formats:
        cmd.extend(["--output", f"{output_file}.json"])
    if 'csv' in export_formats:
        cmd.extend(["--export-csv", f"{output_file}.csv"])
    if 'md' in export_formats:
        cmd.extend(["--export-md", f"{output_file}.md"])

    success, output = run_command(cmd, capture=True)

    if success:
        print("✓ 报告生成成功")
        if 'json' in export_formats:
            print(f"  JSON: {output_file}.json")
        if 'csv' in export_formats:
            print(f"  CSV:  {output_file}.csv")
        if 'md' in export_formats:
            print(f"  MD:   {output_file}.md")
        return True
    else:
        print(f"✗ 报告生成失败: {output}")
        return False


def interactive_mode():
    """交互式模式"""
    print("\n" + "="*50)
    print("🎯 微信聊天记录解析工具 - Windows 版")
    print("="*50)

    # 环境检查
    print("\n1️⃣ 环境检查")
    print("-" * 50)

    checks = {
        'Python': check_python(),
        'vchat': check_vchat(),
        'Whisper': check_whisper(),
        'WeChat': check_wechat()
    }

    if not checks['Python']:
        print("\n✗ Python 是必需的，请先安装")
        return

    if not checks['vchat']:
        print("\n⚠️ vchat 是必需的，需要安装依赖")
        if input("是否立即安装依赖？(y/n): ").lower() == 'y':
            if not install_dependencies():
                print("✗ 依赖安装失败，退出")
                return
        else:
            return

    # 列出群
    print("\n2️⃣ 选择微信群")
    print("-" * 50)

    if not list_groups():
        print("\n手动输入群名")

    group_name = input("\n输入群名: ").strip()
    if not group_name:
        print("✗ 群名不能为空")
        return

    # 选择参数
    print("\n3️⃣ 配置参数")
    print("-" * 50)

    days_input = input("获取近多少天的记录？(默认 1): ").strip()
    days = int(days_input) if days_input.isdigit() else 1

    keywords_input = input("输入关键词（逗号分隔，留空跳过）: ").strip()

    export_input = input("导出格式（json/csv/md，默认 md）: ").strip()
    export_formats = export_input.split('/') if export_input else ['md']

    # 运行报告
    print("\n4️⃣ 生成报告")
    print("-" * 50)

    cmd = [
        sys.executable,
        "wechat_direct.py",
        "--group", group_name,
        "--days", str(days)
    ]

    output_file = f"report_{group_name}_{days}day"

    if 'json' in export_formats:
        cmd.extend(["--output", f"{output_file}.json"])
    if 'csv' in export_formats:
        cmd.extend(["--export-csv", f"{output_file}.csv"])
    if 'md' in export_formats:
        cmd.extend(["--export-md", f"{output_file}.md"])

    if keywords_input:
        cmd.extend(["--keywords", keywords_input])

    success, output = run_command(cmd, capture=True)

    if success:
        print("\n✅ 报告生成成功！")
        print(f"\n生成的文件:")
        if 'md' in export_formats:
            print(f"  • {output_file}.md (Markdown 报告)")
        if 'json' in export_formats:
            print(f"  • {output_file}.json (完整数据)")
        if 'csv' in export_formats:
            print(f"  • {output_file}.csv (Excel 兼容)")
        print(f"\n本目录: {os.getcwd()}")
    else:
        print(f"\n✗ 报告生成失败:")
        print(output)


def main():
    """主程序"""
    os.chdir(Path(__file__).parent)

    if len(sys.argv) > 1:
        # 命令行模式
        if sys.argv[1] == "check":
            print("🔍 环境检查")
            checks = {
                'Python': check_python(),
                'vchat': check_vchat(),
                'Whisper': check_whisper(),
                'WeChat': check_wechat()
            }
            print("\n检查结果:")
            for name, result in checks.items():
                print(f"  {'✓' if result else '✗'} {name}")

        elif sys.argv[1] == "install":
            print("📦 安装依赖")
            if install_dependencies():
                print("✅ 所有依赖安装成功")
            else:
                print("✗ 依赖安装失败")

        elif sys.argv[1] == "groups":
            list_groups()

        else:
            print(f"未知命令: {sys.argv[1]}")
            print("可用命令: check, install, groups")
    else:
        # 交互式模式
        try:
            interactive_mode()
        except KeyboardInterrupt:
            print("\n✗ 已中断")
            sys.exit(1)
        except Exception as e:
            print(f"\n✗ 异常: {e}")
            import traceback
            traceback.print_exc()
            sys.exit(1)


if __name__ == '__main__':
    main()
