#!/usr/bin/env python3
"""
微信语音转文字 - 半自动收集 & 合并工具

完整流程：
  1. 加载导出的报告 JSON（含 [语音] 标记）
  2. 展示待转写的语音列表（按日期分组）
  3. 在微信里逐条操作：右键 → 语音转文字 → 选中 → Cmd+C
  4. 脚本自动捕获剪贴板，关联到对应语音
  5. 完成后自动合并回报告（更新 JSON + Markdown）

用法:
  python3 voice_collect.py                          # 自动查找最新的报告 JSON
  python3 voice_collect.py -f voice_collect_dec.json  # 指定 JSON 文件
  python3 voice_collect.py --start 2025-12-01 --end 2025-12-31  # 先导出再收集
"""

import json
import re
import sys
import os
import pyperclip
import time
from datetime import datetime, timedelta
from pathlib import Path
from collections import defaultdict


def load_report(json_file):
    """加载报告 JSON"""
    with open(json_file, 'r', encoding='utf-8') as f:
        data = json.load(f)

    # 找出所有 [语音] 消息
    voices = []
    for msg in data.get('raw_messages', []):
        if msg.get('type') == 'voice' or msg.get('content', '').strip() == '[语音]':
            voices.append(msg)

    return data, voices


def group_voices_by_date(voices):
    """按日期分组语音"""
    groups = defaultdict(list)
    for v in voices:
        date = v['time'][:10]  # "2025-12-01"
        groups[date].append(v)
    return groups


def display_voice_list(voices, start=0, count=None):
    """显示语音列表"""
    if count is None:
        count = len(voices)

    for i, v in enumerate(voices[start:start+count], start):
        sender = v.get('sender', '未知')
        ts = v.get('time', '')
        # 截取发送人名字（去掉手机号部分）
        if len(sender) > 15:
            sender = sender[:15] + '...'
        print(f"  [{i+1:3d}] {ts}  {sender}")


def save_collected(collected, output_file='voice_collected.json'):
    """保存收集结果"""
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(collected, f, indent=2, ensure_ascii=False)
    print(f"  💾 已保存到 {output_file}")


def merge_into_report(original_data, collected, json_file):
    """将收集结果合并回报告 JSON"""
    # 建立 time -> text 的映射
    time_to_text = {}
    for entry in collected:
        time_to_text[entry['voice_time']] = entry['text']

    # 更新 raw_messages
    updated_count = 0
    for msg in original_data.get('raw_messages', []):
        if msg.get('type') == 'voice' or msg.get('content', '').strip() == '[语音]':
            text = time_to_text.get(msg['time'])
            if text:
                msg['content'] = text
                msg['type'] = 'voice_transcribed'
                updated_count += 1

    # 保存更新后的 JSON
    with open(json_file, 'w', encoding='utf-8') as f:
        json.dump(original_data, f, indent=2, ensure_ascii=False)

    return updated_count


def update_markdown_report(md_file, collected):
    """更新 Markdown 报告中的语音标记"""
    if not Path(md_file).exists():
        return 0

    # 建立 time -> text 的映射
    time_to_text = {}
    for entry in collected:
        time_to_text[entry['voice_time']] = entry['text']

    with open(md_file, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    updated = 0
    new_lines = []

    i = 0
    while i < len(lines):
        line = lines[i]

        # 匹配语音消息行：🎤 **sender** `timestamp`
        match = re.match(r'🎤 \*\*(.+?)\*\* `(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})`', line)

        if match:
            sender = match.group(1)
            ts = match.group(2)
            text = time_to_text.get(ts)

            if text and i + 1 < len(lines):
                # 检查下一行是否是 > [语音] 或 > [语音转写失败]
                next_line = lines[i + 1]
                if next_line.strip().startswith('> [语音') or next_line.strip() == '> [语音]':
                    # 替换为实际文字
                    new_lines.append(line)
                    new_lines.append(f'> {text}\n\n')
                    i += 2
                    updated += 1
                    continue

        # 处理乱码语音消息行（2026-01 的情况）
        # 🎤 **sender** `timestamp` 后面跟着乱码内容
        voice_match = re.match(r'(🎤|💬) \*\*(.+?)\*\* `(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})`', line)
        if voice_match and not match:  # 不是纯语音标记
            sender = voice_match.group(2)
            ts = voice_match.group(3)
            text = time_to_text.get(ts)

            if text:
                # 替换为正确的语音标记
                new_lines.append(f'🎤 **{sender}** `{ts}`\n')
                new_lines.append(f'> {text}\n\n')
                # 跳过乱码行
                i += 1
                while i < len(lines) and not lines[i].strip().startswith(('🎤', '💬', '###', '##', '#')):
                    i += 1
                updated += 1
                continue

        new_lines.append(line)
        i += 1

    with open(md_file, 'w', encoding='utf-8') as f:
        f.writelines(new_lines)

    return updated


def interactive_collect(voices, json_file):
    """交互式收集语音转写"""
    collected = []

    # 检查是否已有之前的收集结果
    collected_file = Path(json_file).stem + '_collected.json'
    if Path(collected_file).exists():
        with open(collected_file, 'r', encoding='utf-8') as f:
            collected = json.load(f)
        print(f"  📂 已加载之前的收集结果: {len(collected)} 条")

        # 标记已收集的语音
        collected_times = set(c['voice_time'] for c in collected)
        remaining = [v for v in voices if v['time'] not in collected_times]
        voices = remaining

    if not voices:
        print("\n  ✅ 所有语音都已收集完毕！")
        return collected

    # 按日期分组显示
    groups = group_voices_by_date(voices)
    print(f"\n  📋 待转写语音: {len(voices)} 条")
    print(f"  📅 涵盖日期: {len(groups)} 天")
    print()

    for date, day_voices in sorted(groups.items()):
        print(f"  ── {date} ({len(day_voices)}条) ──")
        for v in day_voices[:3]:
            sender = v.get('sender', '未知')
            if len(sender) > 12:
                sender = sender[:12]
            print(f"     {v['time'][11:]}  {sender}")
        if len(day_voices) > 3:
            print(f"     ... 还有 {len(day_voices)-3} 条")

    print(f"\n{'='*50}")
    print(f"  🎙️  收集模式")
    print(f"{'='*50}")
    print()
    print(f"  操作步骤:")
    print(f"    1. 在微信里找到对应的语音")
    print(f"    2. 右键 → 语音转文字")
    print(f"    3. 选中文字 → Cmd+C")
    print(f"    4. 在终端按 Enter（脚本自动捕获）")
    print()
    print(f"  命令:")
    print(f"    Enter    = 确认保存当前剪贴板内容")
    print(f"    数字      = 跳转到第N条语音（如 25）")
    print(f"    d        = 删除上一条（误操作）")
    print(f"    s        = 跳过当前语音")
    print(f"    q        = 退出并保存")
    print(f"    merge    = 立即合并到报告")
    print()

    idx = 0  # 当前语音索引

    while idx < len(voices):
        v = voices[idx]
        sender = v.get('sender', '未知')
        if len(sender) > 12:
            sender = sender[:12]

        print(f"\n  [{idx+1}/{len(voices)}] 🎤 {sender}  {v['time']}")

        try:
            cmd = input("  → ").strip()
        except (KeyboardInterrupt, EOFError):
            cmd = 'q'

        # 退出
        if cmd.lower() == 'q':
            break

        # 跳过
        if cmd.lower() == 's':
            idx += 1
            continue

        # 删除上一条
        if cmd.lower() == 'd':
            if collected:
                removed = collected.pop()
                print(f"  🗑️  已删除: [{removed['voice_time']}] {removed['text'][:30]}")
            else:
                print(f"  ⚠️ 没有可删除的条目")
            continue

        # 跳转到指定编号
        if cmd.isdigit():
            target = int(cmd) - 1
            if 0 <= target < len(voices):
                idx = target
                continue
            else:
                print(f"  ⚠️ 无效编号，范围: 1-{len(voices)}")
                continue

        # 立即合并
        if cmd.lower() == 'merge':
            do_merge(collected, json_file)
            continue

        # 确认保存（Enter 或其他输入）
        text = pyperclip.paste()
        if text and text.strip() and text.strip() != '[语音]' and len(text.strip()) > 1:
            text = text.strip()
            preview = text[:50] + "..." if len(text) > 50 else text
            print(f"  ✅ {preview}")

            collected.append({
                'voice_time': v['time'],
                'voice_sender': v.get('sender', '未知'),
                'text': text,
                'collected_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            })
            save_collected(collected, collected_file)
            idx += 1
        else:
            print(f"  ⚠️ 剪贴板为空，请先在微信里选中文字并 Cmd+C")
            print(f"     然后按 Enter，或 s=跳过, q=退出")

    # 最终保存
    if collected:
        save_collected(collected, collected_file)

    return collected


def do_merge(collected, json_file):
    """执行合并"""
    if not collected:
        print("  ⚠️ 没有收集数据，无法合并")
        return

    # 合并到 JSON
    original_data, _ = load_report(json_file)
    json_updated = merge_into_report(original_data, collected, json_file)
    print(f"  ✅ JSON 已更新: {json_updated} 条语音")

    # 合并到 Markdown
    # 找对应的 MD 文件
    md_candidates = []
    stem = Path(json_file).stem
    for suffix in ['_cleaned', '']:
        md_file = f"{stem}{suffix}.md"
        if Path(md_file).exists():
            md_candidates.append(md_file)

    # 也检查不含 collect 前缀的
    # voice_collect_dec.json -> report-20251201-20251231.md
    date_match = re.search(r'(\d{8})-(\d{8})', stem)
    if date_match:
        start_date = date_match.group(1)
        end_date = date_match.group(2)
        # 尝试多种格式
        for fmt in [
            f"report-{start_date}-{end_date}.md",
            f"report-{start_date}-{end_date}_cleaned.md",
        ]:
            if Path(fmt).exists() and fmt not in md_candidates:
                md_candidates.append(fmt)

    for md_file in md_candidates:
        md_updated = update_markdown_report(md_file, collected)
        print(f"  ✅ Markdown 已更新: {md_file} ({md_updated} 条)")

    if not md_candidates:
        print("  ⚠️ 没找到对应的 Markdown 报告，请手动指定")


def main():
    # 解析参数
    json_file = None
    export_range = None

    args = sys.argv[1:]
    i = 0
    while i < len(args):
        if args[i] == '-f' and i + 1 < len(args):
            json_file = args[i + 1]
            i += 2
        elif args[i] == '--start' and i + 1 < len(args):
            export_range = export_range or {}
            export_range['start'] = args[i + 1]
            i += 2
        elif args[i] == '--end' and i + 1 < len(args):
            export_range = export_range or {}
            export_range['end'] = args[i + 1]
            i += 2
        elif args[i] == '--merge-only':
            # 仅合并已有的收集结果
            json_file = args[i + 1] if i + 1 < len(args) else None
            do_merge_only(json_file)
            return
        else:
            i += 1

    # 如果需要先导出
    if export_range:
        print(f"📥 先导出 {export_range['start']} ~ {export_range['end']} 的数据...")
        start_date = export_range['start'].replace('-', '')
        end_date = export_range['end'].replace('-', '')
        json_file = f"voice_collect_{start_date}_{end_date}.json"

        cmd = f"python3 wechat_direct.py --group '白鹿泉边' --use-db --format json --start {export_range['start']} --end {export_range['end']} --output {json_file}"
        os.system(cmd)

    # 自动查找 JSON 文件
    if not json_file:
        # 查找 voice_collect_*.json 或最近的报告 JSON
        candidates = sorted(Path('.').glob('voice_collect_*.json'))
        if candidates:
            json_file = str(candidates[-1])
        else:
            candidates = sorted(Path('.').glob('report-*.json'))
            if candidates:
                json_file = str(candidates[-1])
            else:
                print("❌ 没有找到报告 JSON，请先导出或用 -f 指定")
                print("   python3 voice_collect.py -f report-20251201-20251231.json")
                return

    print(f"\n📂 加载: {json_file}")

    # 加载报告
    data, voices = load_report(json_file)

    if not voices:
        print("  ✅ 没有需要转写的语音消息")
        return

    print(f"  🎤 语音消息: {len(voices)} 条")

    # 交互收集
    collected = interactive_collect(voices, json_file)

    # 最终合并
    if collected:
        print(f"\n{'='*50}")
        print(f"  🔄 合并收集结果到报告...")
        print(f"{'='*50}")
        do_merge(collected, json_file)

    print(f"\n  🎉 完成！共收集 {len(collected)} 条语音转写")


def do_merge_only(json_file):
    """仅合并模式"""
    if not json_file:
        candidates = sorted(Path('.').glob('voice_collect_*_collected.json'))
        if not candidates:
            print("❌ 没有找到收集结果文件")
            return
        collected_file = str(candidates[-1])
    else:
        collected_file = Path(json_file).stem + '_collected.json'

    # 找原始 JSON
    stem = Path(collected_file).stem.replace('_collected', '')
    json_file = f"{stem}.json"

    if not Path(json_file).exists():
        print(f"❌ 原始报告不存在: {json_file}")
        return

    with open(collected_file, 'r', encoding='utf-8') as f:
        collected = json.load(f)

    print(f"📂 收集结果: {len(collected)} 条")
    do_merge(collected, json_file)


if __name__ == '__main__':
    main()