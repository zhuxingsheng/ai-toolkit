#!/usr/bin/env python3
"""
export_csv.py - 将 wechat_parser.py 的 JSON 输出转换为 CSV
支持完整聊天记录导出
"""

import json
import csv
import sys
from pathlib import Path


def json_to_csv(json_file, csv_file):
    """从 JSON 报告提取原始消息并导出为 CSV"""

    try:
        with open(json_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except FileNotFoundError:
        print(f"✗ 找不到文件: {json_file}")
        sys.exit(1)
    except json.JSONDecodeError:
        print(f"✗ JSON 格式错误: {json_file}")
        sys.exit(1)

    messages = data.get('raw_messages', [])

    if not messages:
        print("⚠ 没有找到聊天记录")
        return

    try:
        with open(csv_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(
                f,
                fieldnames=['time', 'sender', 'content', 'type'],
                extrasaction='ignore'
            )
            writer.writeheader()
            writer.writerows(messages)

        print(f"✓ 已导出 {len(messages)} 条消息到 {csv_file}")

        # 打印统计
        stats = data.get('stats', {})
        if stats:
            print(f"\n📊 统计信息：")
            print(f"  - 总消息数: {stats.get('total_messages', 0)}")
            print(f"  - 活跃天数: {stats.get('active_days', 0)}")
            print(f"  - 主要发言人: {stats.get('lead_speaker_name', 'N/A')} ({stats.get('lead_speaker_percentage', 0)}%)")

    except IOError as e:
        print(f"✗ 无法写入文件: {e}")
        sys.exit(1)


def main():
    if len(sys.argv) < 3:
        print("用法: python3 export_csv.py <input.json> <output.csv>")
        print("示例: python3 export_csv.py report.json chat.csv")
        sys.exit(1)

    json_file = sys.argv[1]
    csv_file = sys.argv[2]

    json_to_csv(json_file, csv_file)


if __name__ == '__main__':
    main()
