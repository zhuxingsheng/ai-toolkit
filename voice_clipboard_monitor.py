#!/usr/bin/env python3
"""
微信语音转文字 - 右键自动采集（纯 MD 模式）

流程：
  1. 脚本从 MD 文件中解析出未转写的语音条目
  2. 显示上下文，等待你在微信里右键语音
  3. 脚本检测到右键 → 自动点击"语音转文字"
  4. 文字出现后，右键文字 → 脚本自动点击"复制"
  5. 脚本检测到复制 → 自动更新 MD → 跳到下一条
  全程自动，无需手动操作！

首次使用需校准"语音转文字"和"复制"菜单偏移量（仅需一次）。

依赖: pip3 install pynput pyautogui
macOS 权限: 系统设置 → 隐私与安全 → 辅助功能 → 授权终端/Python
"""

import re
import time
import sys
import json
import subprocess
import threading
from pathlib import Path
from queue import Queue

try:
    import pyautogui
except ImportError:
    print("❌ 需要安装 pyautogui: pip3 install pyautogui")
    sys.exit(1)

try:
    from pynput.mouse import Listener as MouseListener
except ImportError:
    print("❌ 需要安装 pynput: pip3 install pynput")
    sys.exit(1)


# ─── 校准配置 ───

def load_config(path='voice_auto_config.json'):
    """加载校准配置"""
    p = Path(path)
    if p.exists():
        with open(p, 'r', encoding='utf-8') as f:
            cfg = json.load(f)
        # 兼容旧配置：如果没有 copy_dx，标记需要重新校准
        if 'copy_dx' not in cfg:
            cfg['calibrated'] = False
        return cfg
    return {
        'menu_dx': None, 'menu_dy': None,
        'copy_dx': None, 'copy_dy': None,
        'wait_time': 3.0,
        'calibrated': False,
    }


def save_config(config, path='voice_auto_config.json'):
    """保存校准配置"""
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(config, f, indent=2, ensure_ascii=False)


def calibrate(config, rightclick_queue, leftclick_queue):
    """校准'语音转文字'和'复制'菜单偏移量（全部通过鼠标操作定位，无需 Enter）"""
    print("\n🎯 校准菜单位置\n")

    # 校准前清空队列，避免残留事件
    while not rightclick_queue.empty():
        try:
            rightclick_queue.get_nowait()
        except Exception:
            break
    while not leftclick_queue.empty():
        try:
            leftclick_queue.get_nowait()
        except Exception:
            break

    print("📍 第1步：右键点击微信里一条语音消息")
    vx, vy = rightclick_queue.get()
    print(f"   ✅ 语音位置: ({vx}, {vy})\n")

    print("📍 第2步：左键点击'语音转文字'菜单项")
    mx, my = leftclick_queue.get()
    config['menu_dx'] = mx - vx
    config['menu_dy'] = my - vy
    print(f"   ✅ 菜单位置: ({mx}, {my}), 偏移: dx={config['menu_dx']}, dy={config['menu_dy']}\n")

    print("📍 第3步：右键点击转写出来的文字")
    auto_click_transcribe(vx, vy, config)
    print("   转写完成！请右键点击转写文字")
    tx, ty = rightclick_queue.get()
    print(f"   ✅ 文字位置: ({tx}, {ty})\n")

    print("📍 第4步：左键点击'复制'菜单项")
    cx, cy = leftclick_queue.get()
    config['copy_dx'] = cx - tx
    config['copy_dy'] = cy - ty
    print(f"   ✅ 复制位置: ({cx}, {cy}), 偏移: dx={config['copy_dx']}, dy={config['copy_dy']}\n")

    config['calibrated'] = True
    save_config(config)
    print("✅ 校准完成！\n")
    return config


def auto_click_transcribe(x, y, config):
    """自动执行：点击"语音转文字"（偏移量取一半，适配 Retina 缩放）"""
    menu_dx = config['menu_dx'] // 2
    menu_dy = config['menu_dy'] // 2
    wait_time = config.get('wait_time', 3.0)

    tx = int(x + menu_dx)
    ty = int(y + menu_dy)
    print(f"     点击目标: ({tx}, {ty})  偏移: ({menu_dx}, {menu_dy})")

    pyautogui.moveTo(tx, ty, duration=0.2)
    pyautogui.click()
    time.sleep(wait_time)


def auto_click_copy(x, y, config):
    """自动执行：点击"复制"（偏移量取一半，适配 Retina 缩放）"""
    copy_dx = config['copy_dx'] // 2
    copy_dy = config['copy_dy'] // 2

    tx = int(x + copy_dx)
    ty = int(y + copy_dy)
    print(f"     复制目标: ({tx}, {ty})  偏移: ({copy_dx}, {copy_dy})")

    pyautogui.moveTo(tx, ty, duration=0.2)
    pyautogui.click()
    time.sleep(0.5)


# ─── 剪贴板读取 ───
def read_clipboard():
    """读取 macOS 剪贴板文本内容"""
    try:
        result = subprocess.run(['pbpaste', '-Prefer', 'txt'],
                                capture_output=True, text=True, timeout=3)
        if result.returncode == 0:
            return result.stdout.strip()
    except Exception:
        pass
    return None


def clean_clip_text(text):
    """清理剪贴板文本：去除可能带入的 > 前缀和多余空行"""
    if not text:
        return text
    lines = text.split('\n')
    cleaned = []
    for line in lines:
        # 去掉行首的 > 和空格（微信复制时可能带上）
        line = line.lstrip('> ')
        # 去掉行尾的 >
        line = line.rstrip('> ')
        if line:
            cleaned.append(line)
    return ''.join(cleaned) if cleaned else text


# ─── 后台剪贴板监听 ───
def clipboard_watcher(clip_queue, stop_event):
    """后台线程：每 0.2s 轮询剪贴板，有变化就入队"""
    last = read_clipboard()
    while not stop_event.is_set():
        time.sleep(0.2)
        current = read_clipboard()
        if current and current != last:
            clip_queue.put(current)
            last = current
        elif current:
            last = current


# ─── 终端输入监听 ───
def stdin_reader(cmd_queue, stop_event):
    """后台线程：阻塞读取终端输入，放入命令队列"""
    while not stop_event.is_set():
        try:
            cmd = input().strip()
            cmd_queue.put(cmd)
        except (EOFError, KeyboardInterrupt):
            cmd_queue.put('q')
            break


# ─── MD 解析 ───

# 匹配消息行：💬 或 🎤 + **发送者** + `时间`（允许前面有 > 污染）
MSG_PATTERN = re.compile(
    r'^[>\s]*(💬|🎤)\s+\*\*(.+?)\*\*\s+`(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})`\s*$'
)


def parse_md(md_file):
    """
    解析 MD 文件，返回 (lines, messages)
    messages: [{emoji, sender, time, content, header_line, content_line}, ...]
    """
    with open(md_file, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    messages = []
    i = 0
    while i < len(lines):
        m = MSG_PATTERN.match(lines[i].rstrip('\n'))
        if m and i + 1 < len(lines) and lines[i + 1].startswith('>'):
            emoji = m.group(1)
            sender = m.group(2)
            msg_time = m.group(3)
            content = lines[i + 1].lstrip('> ').rstrip('\n')
            messages.append({
                'emoji': emoji,
                'sender': sender,
                'time': msg_time,
                'content': content,
                'header_line': i,
                'content_line': i + 1,
            })
            i += 2
        else:
            i += 1

    return lines, messages


def get_pending_voices(messages):
    """从消息列表中筛选未转写的语音条目"""
    return [m for m in messages if m['emoji'] == '🎤' and m['content'] == '[语音]']


def count_consecutive_voices(messages, msg_idx):
    """从 msg_idx 开始，统计后面连续有多少条未转写的语音（不含自身）"""
    count = 0
    for j in range(msg_idx + 1, len(messages)):
        m = messages[j]
        if m['emoji'] == '🎤' and m['content'] == '[语音]':
            count += 1
        else:
            break
    return count


def show_context(messages, idx):
    """显示语音前后的上下文消息"""
    context_before = []
    for j in range(idx - 1, max(-1, idx - 20), -1):
        if j < 0:
            break
        m = messages[j]
        if m['emoji'] == '🎤' and m['content'] == '[语音]':
            continue
        c = m['content']
        if m['emoji'] == '🎤':
            c = '🎤 ' + m['content'][:35]
        context_before.append((m['time'], m['sender'][:8], c[:40]))
        if len(context_before) >= 3:
            break

    context_after = []
    for j in range(idx + 1, min(len(messages), idx + 20)):
        m = messages[j]
        if m['emoji'] == '🎤' and m['content'] == '[语音]':
            continue
        c = m['content']
        if m['emoji'] == '🎤':
            c = '🎤 ' + m['content'][:35]
        context_after.append((m['time'], m['sender'][:8], c[:40]))
        if len(context_after) >= 3:
            break

    v = messages[idx]
    print(f"   📍 上下文（跳过未转写语音）:")
    for t, s, c in reversed(context_before):
        print(f"      {t}  {s}: {c}")
    print(f"      {v['time']}  🎤 ← 这条语音")
    for t, s, c in context_after:
        print(f"      {t}  {s}: {c}")


def update_md(md_file, lines, content_line, text):
    """
    更新 MD 文件中指定行的语音内容
    同时清理 content_line 之后被污染的空行或 > 行
    """
    # 清理 content_line 后面可能被之前 bug 引入的污染行
    j = content_line + 1
    while j < len(lines):
        stripped = lines[j].strip()
        # 空行正常，跳过
        if stripped == '':
            j += 1
            continue
        # 纯 "> " 或 ">" 是污染行，删除
        if stripped in ('>', '> '):
            lines.pop(j)
            continue
        break

    lines[content_line] = f'> {text}\n'
    with open(md_file, 'w', encoding='utf-8') as f:
        f.writelines(lines)
    return True


def main():
    pyautogui.FAILSAFE = True
    pyautogui.PAUSE = 1

    print("=" * 60)
    print("  🎙️  语音转文字 - 右键自动点击 + 剪贴板采集")
    print("=" * 60)
    print()

    md_file = None
    if len(sys.argv) > 1:
        md_file = sys.argv[1]
    else:
        candidates = sorted(Path('.').glob('report-*.md'))
        if candidates:
            md_file = str(candidates[-1])

    if not md_file or not Path(md_file).exists():
        print("❌ 没有找到报告 MD 文件")
        print("   用法: python3 voice_clipboard_monitor.py <report.md>")
        return

    print(f"📂 加载: {md_file}")
    lines, messages = parse_md(md_file)
    pending = get_pending_voices(messages)

    if not pending:
        print("✅ 所有语音都已转写完成！")
        return

    # 已转写的（用于上下文显示）
    transcribed = [m for m in messages if m['emoji'] == '🎤' and m['content'] != '[语音]']

    total = len(pending)
    print(f"🎤 待转写: {total} 条（已转写: {len(transcribed)} 条）\n")

    # ─── 校准 ───
    # 启动鼠标监听（校准也需要）
    rightclick_queue = Queue()
    leftclick_queue = Queue()
    cmd_queue = Queue()

    def on_click(x, y, button, pressed):
        """pynput 回调：检测鼠标右键和左键"""
        if pressed:
            if button == button.right:
                rightclick_queue.put((x, y))
            elif button == button.left:
                leftclick_queue.put((x, y))

    mouse_listener = MouseListener(on_click=on_click)
    mouse_listener.start()

    config = load_config()

    # 先显示操作说明（无论是否需要校准）
    print("🔑 操作流程：")
    print("   1. 在微信里右键语音 → 脚本自动点击'语音转文字'")
    print("   2. 文字出现后，右键文字 → 脚本自动点击'复制'")
    print("   全程自动，无需手动操作！")
    print()
    print("💡 两次右键全自动：右键语音→自动'语音转文字'，右键文字→自动'复制'")
    print()
    print("⚠️  macOS 需授权：系统设置 → 隐私与安全 → 辅助功能 → 终端/Python")
    print("   按 Ctrl+C 随时退出保存\n")

    if not config.get('calibrated'):
        print("⚠️  首次使用需要校准菜单偏移量\n")
        config = calibrate(config, rightclick_queue, leftclick_queue)
    else:
        print(f"✅ 已校准 (转文字 dx={config['menu_dx']}, dy={config['menu_dy']} | 复制 dx={config['copy_dx']}, dy={config['copy_dy']}, 实际用一半)")
        print(f"   等待时间: {config.get('wait_time', 3.0)}秒")
        print(f"   重新校准: 输入 c 或 rm voice_auto_config.json\n")

    # 启动后台剪贴板监听线程
    clip_queue = Queue()
    stop_event = threading.Event()
    watcher = threading.Thread(target=clipboard_watcher, args=(clip_queue, stop_event), daemon=True)
    watcher.start()

    for i in range(3, 0, -1):
        print(f"   {i} 秒后开始...")
        time.sleep(1)
    print()

    # ─── 定位总览：告诉用户去微信里找哪段 ───
    first_v = pending[0]
    first_msg_idx = messages.index(first_v)
    last_v = pending[-1]
    print(f"📍 语音范围: {first_v['time']} → {last_v['time']}")
    print(f"   请先在微信里滚动到 {first_v['time'][:16]} 左右的位置\n")
    show_context(messages, first_msg_idx)
    print(f"\n   ↑ 找到这条语音附近的位置后，就可以开始右键处理了\n")

    idx = 0
    processed_count = 0

    # 启动终端输入监听
    stdin_thread = threading.Thread(target=stdin_reader, args=(cmd_queue, stop_event), daemon=True)
    stdin_thread.start()

    print("🖱️  鼠标监听已启动（检测右键和左键）\n")

    try:
        while idx < total:
            v = pending[idx]
            # 在 messages 中找到对应的索引
            msg_idx = messages.index(v)

            print(f"{'─' * 60}")
            print(f"  [{idx+1}/{total}] ⏰ {v['time']}  👤 {v['sender'][:12]}")
            consecutive = count_consecutive_voices(messages, msg_idx)
            if consecutive > 0:
                print(f"  🔗 后面还有 {consecutive} 条连续语音，可以一起复制！")
            show_context(messages, msg_idx)

            # ─── 等待右键事件或终端命令 ───
            print()
            print(f"  🔍 请在微信里找到: ⏰ {v['time']}  👤 {v['sender'][:12]} 的语音")
            print("     右键语音 → 自动'语音转文字'")
            print("     转写文字出现后再右键 → 自动'复制'")
            print("     或在终端输入: c=重校准, w5=等5秒, s=跳过, q=退出")

            action = None  # ('rightclick', (x,y)) or ('cmd', cmd_str)
            while action is None:
                # 检查右键队列
                try:
                    pos = rightclick_queue.get(timeout=0.3)
                    action = ('rightclick', pos)
                    break
                except Exception:
                    pass

                # 检查终端命令队列
                try:
                    cmd = cmd_queue.get_nowait()
                    action = ('cmd', cmd)
                    break
                except Exception:
                    pass

            if action[0] == 'cmd':
                cmd = action[1]
                if cmd.lower() == 'q':
                    raise KeyboardInterrupt
                if cmd.lower() == 's':
                    print("  ⏭️  已跳过")
                    idx += 1
                    continue
                if cmd.lower() == 'c':
                    config['calibrated'] = False
                    config = calibrate(config, rightclick_queue, leftclick_queue)
                    continue
                if cmd.startswith('w') and cmd[1:].replace('.', '').isdigit():
                    config['wait_time'] = float(cmd[1:])
                    save_config(config)
                    print(f"  ✓ 等待时间: {config['wait_time']}秒")
                    continue
                # 未知命令，忽略，重新等待
                print(f"  ⚠️  未知命令: {cmd}，请重新操作")
                continue

            # 右键触发 → 自动点击"语音转文字"
            x, y = action[1]
            print(f"  🤖 检测到右键 ({x}, {y})，自动点击'语音转文字'...")
            auto_click_transcribe(x, y, config)
            print(f"  ⏳ 转写完成，右键文字即可自动复制")

            # ─── 等待复制阶段 ───
            print(f"  ⏳ 等待复制...（右键转写文字 → 自动点击'复制'）")

            max_wait = 120
            elapsed = 0
            text = None
            while elapsed < max_wait:
                # 检查右键队列 → 自动点击"复制"
                try:
                    rx, ry = rightclick_queue.get_nowait()
                    print(f"  🤖 检测到右键 ({rx}, {ry})，自动点击'复制'...")
                    auto_click_copy(rx, ry, config)
                except Exception:
                    pass
                # 检查剪贴板
                try:
                    text = clip_queue.get(timeout=0.3)
                    break
                except Exception:
                    elapsed += 0.3

            if not text:
                print(f"  ⚠️  等待超时（{max_wait}秒），跳过此条")
                idx += 1
                continue

            preview = text[:80] + "..." if len(text) > 80 else text
            print(f"  📋 {preview}")

            # 清理剪贴板文本（去掉可能带入的 > 前缀）
            text = clean_clip_text(text)

            # 实时更新 MD
            update_md(md_file, lines, v['content_line'], text)

            # 更新内存中的消息
            v['content'] = text
            print(f"  ✅ 进度: {idx+1}/{total}，剩余 {total - idx - 1} 条")

            processed_count += 1
            idx += 1

    except KeyboardInterrupt:
        print(f"\n\n⏹️  收到 Ctrl+C")

    # 停止鼠标监听
    mouse_listener.stop()
    stop_event.set()

    # 如果队列里还有未处理的复制，显示出来
    leftover = []
    while not clip_queue.empty():
        leftover.append(clip_queue.get_nowait())
    if leftover:
        print(f"\n  ⚠️  队列中还有 {len(leftover)} 条未处理的复制：")
        for i, t in enumerate(leftover):
            print(f"     {i+1}. {t[:60]}")

    print(f"\n{'=' * 60}")
    print(f"   本次转写: {processed_count} 条")
    print(f"   MD 已实时更新")
    print(f"{'=' * 60}")


if __name__ == '__main__':
    main()