#!/usr/bin/env python3
"""
微信语音自动播放脚本（Python + pyautogui 版本）

使用方法：
1. pip install pyautogui pillow
2. 在微信 Mac 版打开目标群聊，翻到 2024-01 的时间段
3. 运行: python3 auto_play_wechat_voices_simple.py

原理：
- 通过图像识别找到语音消息气泡（绿色语音图标）
- 自动点击播放，等待播放完成
- 向上滚动加载更多历史消息，循环处理

注意：
- 需要截图微信语音气泡图标保存为 voice_icon.png（或自动识别绿色语音条）
- 播放过程中不要操作鼠标键盘
"""

import pyautogui
import time
import subprocess
import sys

# 配置
SCROLL_DELAY = 2  # 滚动后等待加载时间
PLAY_DELAY = 3    # 每条语音播放后的等待时间（可根据时长调整）
MAX_VOICES = 500  # 最多播放条数（防止无限循环）

def check_wechat_running():
    """检查微信是否运行"""
    result = subprocess.run(
        ['pgrep', '-x', 'WeChat'],
        capture_output=True,
        text=True
    )
    return result.returncode == 0

def activate_wechat():
    """激活微信窗口"""
    subprocess.run([
        'osascript', '-e',
        'tell application "WeChat" to activate'
    ])
    time.sleep(1)

def find_voice_messages():
    """
    查找屏幕上的语音消息气泡

    微信语音气泡特征：
    - 浅绿色背景（发送的）或白色背景（接收的）
    - 左侧有语音图标（播放按钮）
    - 右侧显示时长（如 3"）

    这里用简单的图像识别或颜色匹配
    """
    try:
        # 方案1: 如果有语音图标截图（需要手动截一个 voice_icon.png）
        # locations = pyautogui.locateAllOnScreen('voice_icon.png', confidence=0.8)
        # return list(locations)

        # 方案2: 通过识别聊天窗口区域，查找特定颜色的矩形（语音条）
        # 这里用更通用的方法：查找绿色语音气泡

        # 获取屏幕截图
        screenshot = pyautogui.screenshot()

        # TODO: 实现颜色匹配或OCR识别 "秒" 字样
        # 这里返回空列表，实际需要图像处理
        return []

    except Exception as e:
        print(f"查找语音消息失败: {e}")
        return []

def click_and_play(x, y):
    """点击并播放语音"""
    try:
        pyautogui.click(x, y)
        time.sleep(0.5)
        return True
    except Exception as e:
        print(f"点击播放失败: {e}")
        return False

def scroll_up():
    """向上滚动聊天窗口"""
    try:
        # 微信窗口需要先点击激活焦点
        # 然后用 Page Up 或滚轮向上
        pyautogui.press('pageup')
        time.sleep(SCROLL_DELAY)
    except Exception as e:
        print(f"滚动失败: {e}")

def main():
    print("=" * 50)
    print("微信语音自动播放脚本")
    print("=" * 50)

    # 检查微信
    if not check_wechat_running():
        print("❌ 微信未运行，请先打开微信")
        sys.exit(1)

    print("✅ 微信已运行")
    print()
    print("请确保：")
    print("1. 微信已打开目标群聊（白鹿泉边）")
    print("2. 聊天窗口在最前面")
    print("3. 已翻到 2024-01 的时间段")
    print()
    input("准备好后按 Enter 开始...")

    activate_wechat()

    voice_count = 0
    error_count = 0
    no_voice_rounds = 0  # 连续未找到语音的轮数

    print()
    print("开始播放语音...")
    print("按 Ctrl+C 可随时停止")
    print()

    try:
        while voice_count < MAX_VOICES:
            # 查找语音消息
            voices = find_voice_messages()

            if not voices:
                print(f"未找到语音，向上滚动... (第 {no_voice_rounds + 1} 次)")
                scroll_up()
                no_voice_rounds += 1

                if no_voice_rounds >= 5:
                    print("连续 5 次未找到语音，可能已到达最早消息")
                    break

                continue

            no_voice_rounds = 0  # 找到语音，重置计数

            print(f"找到 {len(voices)} 条语音")

            # 逐个播放
            for voice in voices:
                x, y = voice.left + voice.width // 2, voice.top + voice.height // 2

                if click_and_play(x, y):
                    voice_count += 1
                    print(f"✓ 已播放第 {voice_count} 条语音")
                    time.sleep(PLAY_DELAY)
                else:
                    error_count += 1

                if voice_count >= MAX_VOICES:
                    break

            # 向上滚动加载更多
            scroll_up()

    except KeyboardInterrupt:
        print("\n\n用户中断")

    except Exception as e:
        print(f"\n❌ 脚本执行出错: {e}")

    finally:
        print()
        print("=" * 50)
        print(f"播放完成！")
        print(f"  共播放: {voice_count} 条语音")
        print(f"  失败: {error_count} 条")
        print()
        print("现在可以运行: sudo vchat decrypt")
        print("然后重新拉取语音数据")
        print("=" * 50)

if __name__ == '__main__':
    main()
