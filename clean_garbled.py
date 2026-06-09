#!/usr/bin/env python3
"""
清洗微信聊天记录报告，过滤乱码和异常内容
"""

import re
import json
from pathlib import Path


def has_garbled_content(text: str) -> bool:
    """检测文本是否包含乱码"""
    # 检测控制字符（除了换行、回车、制表符）
    control_chars = re.findall(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', text)
    if len(control_chars) > 0:
        return True

    # 检测大量非打印字符
    non_printable = sum(1 for c in text if not c.isprintable() and c not in '\n\r\t ')
    if non_printable > len(text) * 0.1:  # 超过10%是非打印字符
        return True

    return False


def clean_markdown_report(input_file: str, output_file: str):
    """清洗Markdown报告，过滤乱码消息"""
    with open(input_file, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    cleaned_lines = []
    skip_until_next_message = False
    garbled_count = 0
    current_message_time = None

    i = 0
    while i < len(lines):
        line = lines[i]

        # 检测是否是新的消息行（以 💬 或 🎤 开头）
        is_message_start = line.strip().startswith('💬') or line.strip().startswith('🎤')

        if is_message_start:
            # 提取消息时间
            time_match = re.search(r'`(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})`', line)
            if time_match:
                current_message_time = time_match.group(1)

            # 检查这条消息是否包含乱码（检查当前行和接下来的几行）
            message_lines = [line]
            j = i + 1
            while j < len(lines) and not (lines[j].strip().startswith('💬') or lines[j].strip().startswith('🎤')):
                message_lines.append(lines[j])
                j += 1

            # 检查整个消息块是否包含乱码
            message_text = ''.join(message_lines)
            if has_garbled_content(message_text):
                garbled_count += 1
                # 标记为转写失败
                cleaned_lines.append(f"🎤 **未知** `{current_message_time}`\n")
                cleaned_lines.append("> [语音转写失败]\n")
                cleaned_lines.append("\n")
                # 跳过整个消息块
                i = j
                continue
            else:
                # 正常消息，添加所有行
                cleaned_lines.extend(message_lines)
                i = j
                continue

        # 非消息行，直接添加
        cleaned_lines.append(line)
        i += 1

    # 写入清洗后的报告
    with open(output_file, 'w', encoding='utf-8') as f:
        f.writelines(cleaned_lines)

    return garbled_count


def main():
    import sys
    import glob

    # 支持命令行参数：python3 clean_garbled.py [report.md ...]
    if len(sys.argv) > 1:
        input_files = sys.argv[1:]
    else:
        # 默认清洗所有 report-*.md 文件（排除已清洗的 _cleaned 文件）
        input_files = [f for f in glob.glob('report-*.md') if '_cleaned' not in f]

    if not input_files:
        print("❌ 没有找到需要清洗的报告文件")
        print("用法: python3 clean_garbled.py [report.md ...]")
        print("      不传参数时自动清洗当前目录下所有 report-*.md 文件")
        return

    for input_file in input_files:
        if not Path(input_file).exists():
            print(f"❌ 文件不存在: {input_file}")
            continue

        # 生成输出文件名：report-xxx.md → report-xxx_cleaned.md
        p = Path(input_file)
        output_file = str(p.with_name(p.stem + '_cleaned' + p.suffix))

        print(f"\n🧹 正在清洗: {input_file}")
        garbled_count = clean_markdown_report(input_file, output_file)
        print(f"   ✅ 过滤了 {garbled_count} 条乱码消息 → {output_file}")

    print(f"\n🎉 全部清洗完成！")


if __name__ == '__main__':
    main()
