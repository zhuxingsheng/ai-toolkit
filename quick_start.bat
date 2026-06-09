@echo off
chcp 65001 > /dev/null
setlocal enabledelayedexpansion

REM Windows 快速启动脚本
REM 用法: 双击运行或在 PowerShell 中运行 .\quick_start.bat

cd /d "%~dp0"

echo.
echo ========================================
echo 微信聊天记录解析工具 - Windows 快速启动
echo ========================================
echo.

REM 检查 Python
echo 检查 Python...
python --version >/dev/null 2>&1
if errorlevel 1 (
    echo ✗ Python 未找到，请先安装 Python 3.11+
    echo 访问: https://www.python.org/downloads/
    pause
    exit /b 1
)
echo ✓ Python 已安装

REM 运行启动脚本
echo.
echo 启动交互式配置界面...
echo.

python quick_start_windows.py

pause
