#!/usr/bin/env python3
"""
export_markdown.py - 将 wechat_parser.py 的 JSON 输出转换为 Markdown
包含统计、排行榜、热词和完整聊天记录
"""

import json
import sys
from pathlib import Path


def json_to_markdown(json_file, md_file):
    """从 JSON 报告生成 Markdown 报告"""

    try:
        with open(json_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except FileNotFoundError:
        print(f"✗ 找不到文件: {json_file}")
        sys.exit(1)
    except json.JSONDecodeError:
        print(f"✗ JSON 格式错误: {json_file}")
        sys.exit(1)

    stats = data.get('stats', {})
    messages = data.get('raw_messages', [])
    leaderboard = data.get('leaderboard', [])
    heatmap = data.get('heatmap', [])
    quotes = data.get('quotes', [])
    daily_activity = data.get('daily_activity', [])

    try:
        with open(md_file, 'w', encoding='utf-8') as f:
            # 标题
            f.write("# 微信聊天记录报告\n\n")

            # 生成时间
            if messages:
                first_time = messages[0]['time']
                last_time = messages[-1]['time']
                f.write(f"📅 **时间范围**: {first_time} ~ {last_time}\n\n")

            # ========== 统计信息 ==========
            f.write("## 📊 统计信息\n\n")
            f.write("| 指标 | 数值 |\n")
            f.write("|------|------|\n")
            f.write(f"| 总消息数 | {stats.get('total_messages', 0)} |\n")
            f.write(f"| 文字消息 | {stats.get('text_messages', 0)} |\n")
            f.write(f"| 语音消息 | {stats.get('voice_messages', 0)} |\n")
            f.write(f"| 活跃天数 | {stats.get('active_days', 0)} |\n")
            f.write(f"| 主要发言人 | {stats.get('lead_speaker_name', 'N/A')} |\n")
            f.write(f"| 主要发言人占比 | {stats.get('lead_speaker_percentage', 0)}% |\n")
            f.write("\n")

            # ========== 每日活跃度 ==========
            if daily_activity:
                f.write("## 📈 每日活跃度\n\n")
                f.write("| 日期 | 消息数 |\n")
                f.write("|------|--------|\n")
                for day in daily_activity:
                    f.write(f"| {day['date']} | {day['count']} |\n")
                f.write("\n")

            # ========== 发言排行榜 ==========
            if leaderboard:
                f.write("## 🏆 发言排行榜\n\n")
                for rank_item in leaderboard:
                    rank = rank_item['rank']
                    name = rank_item['name']
                    count = rank_item['count']
                    percentage = rank_item['percentage']
                    # 添加排名奖牌
                    medal = ["🥇", "🥈", "🥉"][rank - 1] if rank <= 3 else f"#{rank}"
                    f.write(f"{medal} **{name}** — {count} 条消息 ({percentage}%)\n")
                f.write("\n")

            # ========== 热门话题 ==========
            if heatmap:
                f.write("## 🔥 热门话题\n\n")
                # 按频数排序
                sorted_heat = sorted(heatmap, key=lambda x: x['count'], reverse=True)
                for heat in sorted_heat:
                    name = heat['name']
                    count = heat['count']
                    f.write(f"- **{name}** — 提及 {count} 次\n")
                f.write("\n")

            # ========== 金句摘抄 ==========
            if quotes:
                f.write("## 💭 精彩观点\n\n")
                for i, quote in enumerate(quotes[:8], 1):
                    text = quote['text']
                    who = quote['who']
                    date = quote['date']
                    tag = quote.get('tag', '分享')
                    f.write(f"### {i}. {who} ({date})\n\n")
                    f.write(f"> {text}\n\n")
                    f.write(f"*标签: {tag}*\n\n")

            # ========== 完整聊天记录 ==========
            f.write("## 💬 完整聊天记录\n\n")
            f.write(f"共 {len(messages)} 条消息\n\n")

            # 按时间分组显示
            current_date = None
            for msg in messages:
                time = msg['time']
                date_part = time.split()[0]

                # 新的一天，添加日期标题
                if date_part != current_date:
                    current_date = date_part
                    f.write(f"### 📅 {current_date}\n\n")

                sender = msg['sender']
                content = msg['content']
                msg_type = msg.get('type', 'text')

                # 根据类型标记
                type_icon = "🎤" if msg_type == "voice" else "💬"

                f.write(f"{type_icon} **{sender}** `{time}`\n")
                f.write(f"> {content}\n\n")

            print(f"✓ 已生成 Markdown 报告: {md_file}")
            print(f"  - {len(messages)} 条聊天消息")
            print(f"  - {len(leaderboard)} 位发言人")
            print(f"  - {len(heatmap)} 个热门话题")

    except IOError as e:
        print(f"✗ 无法写入文件: {e}")
        sys.exit(1)


def main():
    if len(sys.argv) < 3:
        print("用法: python3 export_markdown.py <input.json> <output.md>")
        print("示例: python3 export_markdown.py report.json chat_report.md")
        sys.exit(1)

    json_file = sys.argv[1]
    md_file = sys.argv[2]

    json_to_markdown(json_file, md_file)


if __name__ == '__main__':
    main()
