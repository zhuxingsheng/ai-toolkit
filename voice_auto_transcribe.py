#!/usr/bin/env python3
"""
微信语音转文字 - 辅助工具

流程：
  脚本自动：右键 → 语音转文字 → 等待转写
  你手动：   选中文字 → Ctrl+C
  脚本自动：读取剪贴板 → 保存 → 继续下一条

依赖: pip3 install pyautogui pyperclip
"""

import pyautogui
import pyperclip
import time
import json
from pathlib import Path
from datetime import datetime


def countdown(seconds, label=""):
    for i in range(seconds, 0, -1):
        print(f"\r  {label} {i}...", end="", flush=True)
        time.sleep(1)
    print(f"\r  {label} ✅          ")
    return pyautogui.position()


def load_config(path='voice_auto_config.json'):
    p = Path(path)
    if p.exists():
        with open(p, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {
        'menu_dx': None, 'menu_dy': None,
        'wait_time': 3.0,
        'calibrated': False,
    }


def save_config(config, path='voice_auto_config.json'):
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(config, f, indent=2, ensure_ascii=False)


def calibrate(config):
    print("\n🎯 校准菜单位置\n")

    print("📍 第1步：语音消息位置")
    print("   将鼠标移到一条语音消息上")
    input("   按 Enter，3秒后自动捕获...")
    vx, vy = countdown(3, "语音")
    print(f"   → ({vx}, {vy})\n")

    print("📍 第2步：'语音转文字'菜单位置")
    print("   右键点击那条语音，将鼠标移到'语音转文字'上")
    input("   按 Enter，3秒后自动捕获...")
    mx, my = countdown(3, "菜单")
    config['menu_dx'] = mx - vx
    config['menu_dy'] = my - vy
    print(f"   → ({mx}, {my}), 偏移: dx={config['menu_dx']}, dy={config['menu_dy']}\n")

    config['calibrated'] = True
    save_config(config)
    print("✅ 校准完成！\n")
    return config


def auto_click_transcribe(x, y, config):
    """自动执行：右键 → 语音转文字 → 等待"""
    menu_dx = config['menu_dx']
    menu_dy = config['menu_dy']
    wait_time = config.get('wait_time', 3.0)

    # 右键点击语音
    pyautogui.rightClick(x, y)
    time.sleep(0.8)

    # 点击"语音转文字"
    pyautogui.click(x + menu_dx, y + menu_dy)
    time.sleep(wait_time)


def main():
    pyautogui.FAILSAFE = True
    pyautogui.PAUSE = 0.3

    config = load_config()

    print("=" * 50)
    print("  微信语音转文字 - 辅助工具")
    print("=" * 50)

    if not config.get('calibrated'):
        config = calibrate(config)
    else:
        print(f"\n✅ 已校准 (dx={config['menu_dx']}, dy={config['menu_dy']})")
        print(f"   等待时间: {config.get('wait_time', 3.0)}秒")
        print(f"   重新校准: rm voice_auto_config.json\n")

    # 收集语音位置
    print("📍 定位语音消息：")
    print("   鼠标移到语音上 → 按 Enter")
    print("   q=结束定位  c=重新校准  w5=等待5秒\n")

    positions = []
    while True:
        try:
            cmd = input(f"[{len(positions)+1}] ").strip()
        except (KeyboardInterrupt, EOFError):
            break

        if cmd.lower() == 'q':
            break
        if cmd.lower() == 'c':
            config['calibrated'] = False
            config = calibrate(config)
            continue
        if cmd.startswith('w') and cmd[1:].replace('.', '').isdigit():
            config['wait_time'] = float(cmd[1:])
            save_config(config)
            print(f"  ✓ 等待时间: {config['wait_time']}秒")
            continue

        x, y = pyautogui.position()
        positions.append((x, y))
        print(f"  ✓ ({x}, {y})")

    if not positions:
        print("\n没有定位语音，退出。")
        return

    n = len(positions)
    wait_time = config.get('wait_time', 3.0)

    print(f"\n{'='*50}")
    print(f"🎙️  转写 {n} 条语音")
    print(f"{'='*50}")
    print(f"\n每条语音的流程：")
    print(f"  1. 🤖 自动右键 + 语音转文字 + 等{wait_time}秒")
    print(f"  2. 👆 你选中文字 → Ctrl+C")
    print(f"  3. ⏎  按 Enter（脚本读取剪贴板并保存）")
    print(f"\n快捷操作：r=重试  s=跳过  q=中止\n")

    input("按 Enter 开始...\n")

    results = []

    for i, (x, y) in enumerate(positions, 1):
        ts = datetime.now().strftime('%H:%M:%S')
        print(f"{'─'*40}")
        print(f"[{i}/{n}] 🤖 自动点击中...")

        # 清空剪贴板
        pyperclip.copy('')

        # 自动执行右键 + 语音转文字
        auto_click_transcribe(x, y, config)

        print(f"[{i}/{n}] ⏳ 转写完成，请选中文字 → Ctrl+C → 按 Enter")
        print(f"       (r=重试  s=跳过  q=中止)")

        text = None
        while True:
            try:
                cmd = input(f"[{i}/{n}] ").strip()
            except (KeyboardInterrupt, EOFError):
                cmd = 'q'

            if cmd.lower() == 'q':
                # 中止
                results.append({'time': ts, 'text': None, 'status': 'skipped'})
                text = None
                break

            if cmd.lower() == 's':
                results.append({'time': ts, 'text': None, 'status': 'skipped'})
                print(f"  ⏭️  已跳过")
                text = None
                break

            if cmd.lower() == 'r':
                print(f"  🔄 重试...")
                pyperclip.copy('')
                auto_click_transcribe(x, y, config)
                print(f"[{i}/{n}] ⏳ 请选中文字 → Ctrl+C → 按 Enter")
                continue

            # 按 Enter，读取剪贴板
            text = pyperclip.paste()
            if text and text.strip() and text.strip() != '[语音]':
                text = text.strip()
                break
            else:
                print(f"  ⚠️ 剪贴板为空，请先复制文字再按 Enter，或 s=跳过")

        if text:
            preview = text[:60] + "..." if len(text) > 60 else text
            print(f"  ✅ {preview}")
            results.append({'time': ts, 'text': text, 'status': 'ok'})

        # 点击空白处清理
        pyautogui.click(30, 30)
        time.sleep(0.5)

        if cmd.lower() == 'q':
            print(f"\n⏹️  中止，已处理 {i-1}/{n} 条")
            break

    # 保存
    output_file = 'voice_transcriptions.json'
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    ok = sum(1 for r in results if r['status'] == 'ok')
    skip = sum(1 for r in results if r['status'] == 'skipped')

    print(f"\n{'='*50}")
    print(f"✅ 完成！成功 {ok} 条，跳过 {skip} 条")
    print(f"📁 保存到 {output_file}")

    if ok > 0:
        print(f"\n📝 转写内容：")
        for r in results:
            if r['text']:
                print(f"\n[{r['time']}] {r['text']}")


if __name__ == '__main__':
    main()
