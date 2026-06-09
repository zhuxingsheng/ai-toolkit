#!/usr/bin/env python3
"""
微信语音转文字 - OCR 自动识别模式

工作流程：
1. 脚本显示下一条语音的时间和上下文
2. 你在微信里：右键语音 → 点击"语音转文字"
3. 等转写文字出现后，按 Enter 键
4. 脚本自动截屏 → OCR 识别 → 保存到 JSON 和 MD

优点：不需要手动选中文字和复制！
"""

import json
import time
import re
import sys
import subprocess
from pathlib import Path
from datetime import datetime

try:
    import pyautogui
except ImportError:
    print("❌ 需要安装 pyautogui: pip3 install pyautogui")
    sys.exit(1)


def ocr_region(x, y, width, height):
    """对指定区域进行 OCR 识别"""
    # 截取屏幕区域
    screenshot = pyautogui.screenshot(region=(x, y, width, height))

    # 保存到临时文件
    temp_path = '/tmp/wechat_ocr_temp.png'
    screenshot.save(temp_path)

    # 使用 macOS Vision 框架进行 OCR
    script = f'''
import Vision
from Foundation import NSURL

url = NSURL.fileURLWithPath_("{temp_path}")
request = Vision.VNRecognizeTextRequest.alloc().init()
request.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
request.setRecognitionLanguages_(['zh-Hans', 'en'])
request.setUsesLanguageCorrection_(True)

handler = Vision.VNImageRequestHandler.alloc().initWithURL_options_(url, None)
handler.performRequests_error_([request], None)

results = request.results()
texts = []
for obs in results:
    candidate = obs.topCandidates_(1)[0]
    texts.append(candidate.string())

print('\\n'.join(texts))
'''

    result = subprocess.run(
        ['python3', '-c', script],
        capture_output=True,
        text=True,
        timeout=10
    )

    if result.returncode == 0:
        return result.stdout.strip()
    else:
        return None


def load_json_report(json_path):
    """加载 JSON 报告"""
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    return data


def save_json_report(json_path, data):
    """保存 JSON 报告"""
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def update_md(md_path, timestamp, transcribed_text):
    """更新 MD 文件中的语音转写"""
    if not Path(md_path).exists():
        return

    with open(md_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    # 查找包含该时间戳的语音消息
    for i, line in enumerate(lines):
        if timestamp in line and '🎤' in line:
            # 下一行应该是 > [语音]
            if i + 1 < len(lines) and '[语音]' in lines[i + 1]:
                lines[i + 1] = f'> {transcribed_text}\n'
                break

    with open(md_path, 'w', encoding='utf-8') as f:
        f.writelines(lines)


def update_json(data, local_id, transcribed_text):
    """更新 JSON 中的语音转写"""
    for msg in data['raw_messages']:
        if msg.get('local_id') == local_id:
            msg['content'] = transcribed_text
            msg['type'] = 'text'
            break


def show_context(messages, current_idx, collected_map):
    """显示上下文消息"""
    print("   📍 上下文:")

    # 显示前2条
    for i in range(max(0, current_idx - 2), current_idx):
        msg = messages[i]
        time_str = msg['time'][11:19]  # HH:MM:SS
        sender = (msg.get('sender') or '')[:8]
        content = msg.get('content', '')

        # 如果是语音且已转写，显示转写内容
        if msg.get('type') == 'voice' and msg['time'] in collected_map:
            content = '🎤 ' + collected_map[msg['time']][:35]
        elif len(content) > 40:
            content = content[:40]

        print(f"      {time_str}  {sender}: {content}")

    # 显示当前语音
    msg = messages[current_idx]
    time_str = msg['time'][11:19]
    print(f"      {time_str}  🎤 ← 这条语音")

    # 显示后2条
    for i in range(current_idx + 1, min(len(messages), current_idx + 3)):
        msg = messages[i]
        time_str = msg['time'][11:19]
        sender = (msg.get('sender') or '')[:8]
        content = msg.get('content', '')[:40]
        print(f"      {time_str}  {sender}: {content}")


def main():
    print("=" * 60)
    print("  🎙️  微信语音转文字 - OCR 自动识别")
    print("=" * 60)
    print()

    # 检查参数
    if len(sys.argv) < 2:
        print("用法: python3 voice_ocr_monitor.py <report.json>")
        print("示例: python3 voice_ocr_monitor.py report-20250101-20250131.json")
        return

    json_path = sys.argv[1]
    md_path = json_path.replace('.json', '.md')

    # 加载数据
    data = load_json_report(json_path)
    messages = data['raw_messages']

    # 筛选待转写的语音
    voices_to_process = []
    collected_map = {}

    for i, msg in enumerate(messages):
        if msg.get('type') == 'voice' and msg.get('content') == '[语音]':
            voices_to_process.append((i, msg))
        elif msg.get('type') == 'voice' and msg.get('content') != '[语音]':
            collected_map[msg['time']] = msg['content']

    if not voices_to_process:
        print("✅ 所有语音都已转写完成！")
        return

    print(f"📂 加载: {json_path}")
    print(f"🎤 待转写: {len(voices_to_process)} 条（已转写: {len(collected_map)} 条）")
    print()
    print("🔑 OCR 自动模式：")
    print("   1. 脚本显示下一条语音信息")
    print("   2. 你在微信里：右键语音 → 点击'语音转文字'")
    print("   3. 等转写文字出现后，回到终端按 Enter")
    print("   4. 脚本自动截屏 OCR → 保存")
    print()
    print("⚠️  请确保微信窗口可见，且转写文字显示在屏幕上")
    print("   按 Ctrl+C 随时退出")
    print()

    # 校准：让用户指定转写文字出现的位置
    print("📍 首次使用需要校准转写文字的位置")
    print("   请在微信里对任意一条语音执行'语音转文字'")
    print("   然后将鼠标移到转写出的文字上")
    input("   准备好后按 Enter...")

    text_x, text_y = pyautogui.position()
    print(f"   ✅ 文字位置: ({text_x}, {text_y})")

    # OCR 区域参数（相对于文字位置的偏移）
    ocr_offset_x = -100  # 向左扩展
    ocr_offset_y = -20   # 向上扩展
    ocr_width = 400      # 宽度
    ocr_height = 200     # 高度

    print(f"   OCR 区域: {ocr_width}x{ocr_height} 像素")
    print()

    input("按 Enter 开始转写流程...")
    print()

    processed_count = 0

    for idx, (msg_idx, voice_msg) in enumerate(voices_to_process):
        try:
            print(f"{'─' * 60}")
            print(f"[{idx + 1}/{len(voices_to_process)}] ⏰ {voice_msg['time']}")
            print(f"  👤 {(voice_msg.get('sender') or '未知')[:20]}")
            print()

            show_context(messages, msg_idx, collected_map)
            print()

            print("👉 请执行:")
            print("   1. 在微信里找到这条语音")
            print("   2. 右键 → 点击'语音转文字'")
            print("   3. 等转写文字出现")
            print("   4. 回到这里按 Enter")
            print()

            input("按 Enter 继续 (Ctrl+C 退出)...")

            print("  🔍 OCR 识别中...")

            # 计算 OCR 区域
            region_x = text_x + ocr_offset_x
            region_y = text_y + ocr_offset_y

            # OCR 识别
            text = ocr_region(region_x, region_y, ocr_width, ocr_height)

            if text and len(text) > 5:
                print(f"  📋 识别结果: {text[:80]}...")

                # 更新 JSON
                update_json(data, voice_msg['local_id'], text)
                save_json_report(json_path, data)

                # 更新 MD
                update_md(md_path, voice_msg['time'], text)

                # 更新 collected_map
                collected_map[voice_msg['time']] = text

                processed_count += 1
                print(f"  ✅ 已保存 (JSON + MD)")
            else:
                print("  ⚠️  未能识别到文字，请重试或跳过")
                print("     提示：确保转写文字在屏幕上可见")

            print()
            time.sleep(0.5)

        except KeyboardInterrupt:
            print("\n\n⏹️  收到 Ctrl+C，已保存所有结果")
            break

    print()
    print("=" * 60)
    print(f"✅ 本次转写: {processed_count} 条")
    print(f"   MD 和 JSON 已实时更新")
    print("=" * 60)


if __name__ == '__main__':
    main()
