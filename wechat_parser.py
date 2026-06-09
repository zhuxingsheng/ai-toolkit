#!/usr/bin/env python3
"""
微信聊天记录解析器 - 从 group-daily skill 提取
支持解析聊天记录并生成结构化数据
"""

import json
import re
from collections import defaultdict, Counter
from datetime import datetime
import argparse


def parse_chat_log(log_file):
    """
    解析聊天记录文件
    格式支持: [时间] 发言人: 内容
    """
    messages = []
    with open(log_file, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            # 正则匹配: [时间] 发言人: 内容
            match = re.match(r'\[([^\]]+)\]\s+([^:]+):\s*(.*)', line)
            if match:
                time_str, sender, content = match.groups()
                messages.append({
                    'time': time_str,
                    'sender': sender,
                    'content': content,
                    'type': 'text'
                })
    return messages


def extract_stats(messages, lead_speaker_name=None):
    """提取统计数据"""
    total = len(messages)
    text_count = sum(1 for m in messages if m['type'] == 'text')
    voice_count = sum(1 for m in messages if m['type'] == 'voice')

    sender_counts = Counter(m['sender'] for m in messages)

    if lead_speaker_name and lead_speaker_name in sender_counts:
        lead_count = sender_counts[lead_speaker_name]
        lead_percentage = int(lead_count / total * 100) if total > 0 else 0
    else:
        # 自动选择发言最多的人
        lead_speaker_name, lead_count = sender_counts.most_common(1)[0]
        lead_percentage = int(lead_count / total * 100) if total > 0 else 0

    # 计算活跃天数
    dates = set()
    for m in messages:
        try:
            date = m['time'].split()[0]
            dates.add(date)
        except:
            pass

    return {
        'total_messages': total,
        'text_messages': text_count,
        'voice_messages': voice_count,
        'lead_speaker_messages': lead_count,
        'lead_speaker_name': lead_speaker_name,
        'lead_speaker_percentage': lead_percentage,
        'active_days': len(dates)
    }


def extract_leaderboard(messages, top_n=8):
    """提取发言排行榜"""
    sender_counts = Counter(m['sender'] for m in messages)
    total = len(messages)

    leaderboard = []
    for rank, (sender, count) in enumerate(sender_counts.most_common(top_n), 1):
        percentage = int(count / total * 100) if total > 0 else 0
        leaderboard.append({
            'rank': rank,
            'name': sender,
            'count': count,
            'breakdown': f"文字{count}",
            'percentage': percentage
        })

    return leaderboard


def extract_heatmap(messages, keywords=None):
    """提取热词热股"""
    if keywords is None:
        keywords = [
            '芯片', '半导体', '中国卫星', '张江高科', '机器人',
            'ETF', '凯中精密', '巨化股份', '人工智能', '电力',
            '宁波战法', '打分体系', '补缺口', '60日线'
        ]

    keyword_counts = defaultdict(int)
    for m in messages:
        content = m['content']
        for keyword in keywords:
            if keyword in content:
                keyword_counts[keyword] += 1

    heatmap = []
    colors = ['accent', 'accent2', 'blue', 'green', 'purple', 'orange']
    for idx, (keyword, count) in enumerate(
        sorted(keyword_counts.items(), key=lambda x: x[1], reverse=True)[:8]
    ):
        heatmap.append({
            'name': keyword,
            'count': count,
            'category': '热门话题',
            'color': colors[idx % len(colors)]
        })

    return heatmap


def extract_quotes(messages, lead_speaker_name, max_quotes=8):
    """提取金句"""
    quotes = []
    lead_messages = [m for m in messages if m['sender'] == lead_speaker_name]

    # 选择较长的消息作为金句
    for m in sorted(lead_messages, key=lambda x: len(x['content']), reverse=True)[:max_quotes]:
        if len(m['content']) > 20:
            quotes.append({
                'text': m['content'][:100],
                'who': lead_speaker_name,
                'date': m['time'].split()[0],
                'tag': '观点分享'
            })

    return quotes


def extract_daily_activity(messages):
    """提取每日活跃度"""
    daily_counts = defaultdict(int)

    for m in messages:
        try:
            date_part = m['time'].split()[0]
            daily_counts[date_part] += 1
        except:
            pass

    daily_activity = []
    for date in sorted(daily_counts.keys()):
        daily_activity.append({
            'date': date,
            'count': daily_counts[date]
        })

    return daily_activity


def generate_report(chat_log_file, lead_speaker_name=None, custom_keywords=None):
    """生成完整报告数据"""
    messages = parse_chat_log(chat_log_file)

    if not messages:
        print("警告：没有解析到消息")
        return None

    stats = extract_stats(messages, lead_speaker_name)
    leaderboard = extract_leaderboard(messages)
    heatmap = extract_heatmap(messages, custom_keywords)
    quotes = extract_quotes(messages, stats['lead_speaker_name'])
    daily_activity = extract_daily_activity(messages)

    return {
        'stats': stats,
        'leaderboard': leaderboard,
        'heatmap': heatmap,
        'quotes': quotes,
        'daily_activity': daily_activity,
        'raw_messages': messages
    }


def main():
    parser = argparse.ArgumentParser(
        description='微信聊天记录解析工具',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  python wechat_parser.py --chat-log chat.txt --output report.json
  python wechat_parser.py --chat-log chat.txt --output report.json --lead-speaker 张三
  python wechat_parser.py --chat-log chat.txt --output report.json --keywords 芯片,人工智能,ETF
        """
    )
    parser.add_argument('--chat-log', required=True, help='聊天记录文件路径')
    parser.add_argument('--output', required=True, help='输出JSON文件路径')
    parser.add_argument('--lead-speaker', help='主要发言人名称（可选，默认自动选择）')
    parser.add_argument('--keywords', help='自定义关键词，逗号分隔（可选）')

    args = parser.parse_args()

    custom_keywords = None
    if args.keywords:
        custom_keywords = [k.strip() for k in args.keywords.split(',')]

    data = generate_report(args.chat_log, args.lead_speaker, custom_keywords)

    if data:
        with open(args.output, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"✓ 报告已保存到 {args.output}")
        print(f"  总消息数: {data['stats']['total_messages']}")
        print(f"  活跃天数: {data['stats']['active_days']}")
        print(f"  主要发言人: {data['stats']['lead_speaker_name']} ({data['stats']['lead_speaker_percentage']}%)")
    else:
        print("✗ 报告生成失败")


if __name__ == '__main__':
    main()
