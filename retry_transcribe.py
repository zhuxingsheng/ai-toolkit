#!/usr/bin/env python3
"""
retry_transcribe.py - 从转写日志重跑失败的语音条目

使用场景：语音转写部分失败后，刷新微信数据（sudo vchat decrypt），再重跑失败条目。

用法：
    # 查看日志内容
    python3 retry_transcribe.py --log report_transcribe_log.json --show

    # 重跑失败条目（覆盖原 JSON 中的语音内容）
    python3 retry_transcribe.py --log report_transcribe_log.json --json report.json

    # 重跑并更新 Markdown 报告
    python3 retry_transcribe.py --log report_transcribe_log.json --json report.json --update-md report.md
"""

import json
import sys
import argparse
from pathlib import Path

# 复用 wechat_direct 的 WechatReader
from wechat_direct import WechatReader, export_markdown


def show_log(log_file):
    """展示日志中的失败条目"""
    with open(log_file, 'r', encoding='utf-8') as f:
        log_data = json.load(f)

    print(f"群名: {log_data['group']}")
    print(f"语音总数: {log_data['total_voice']}")
    print(f"成功: {log_data['success']}")
    print(f"失败: {log_data['failed']}")
    print()

    if not log_data['failed_items']:
        print("✅ 无失败条目，无需重跑")
        return

    print(f"失败条目 ({len(log_data['failed_items'])} 条):")
    print("-" * 70)
    for item in log_data['failed_items']:
        reason_desc = {
            'local_id_not_found': '无法匹配 local_id（可能需要 sudo vchat decrypt）',
            'transcribe_failed': 'Whisper 转写失败（可能需要 sudo vchat decrypt）',
        }.get(item['reason'], item['reason'])

        local_id_str = f"local_id={item.get('local_id', 'N/A')}"
        print(f"  [{item['time']}] {item['sender']} — {reason_desc} ({local_id_str})")


def retry_failed(log_file, json_file, update_md=None, retries=2):
    """重跑失败条目，更新 JSON 中的消息内容"""

    with open(log_file, 'r', encoding='utf-8') as f:
        log_data = json.load(f)

    if not log_data['failed_items']:
        print("✅ 无失败条目，无需重跑")
        return

    with open(json_file, 'r', encoding='utf-8') as f:
        data = json.load(f)

    group_name = log_data['group']
    reader = WechatReader(group_name)

    # 获取最新的语音索引（可能 decrypt 后有新数据）
    voice_index = reader.get_voice_index()

    messages = data.get('raw_messages', [])
    success = 0
    still_failed = 0
    new_failed_items = []

    for item in log_data['failed_items']:
        local_id = item.get('local_id')
        time_str = item['time']

        # 如果之前没有 local_id，这次再试匹配
        if not local_id:
            local_id = voice_index.get(time_str)
            # 再尝试短格式
            if not local_id:
                parts = time_str.split(':')
                if len(parts) >= 2:
                    time_short = parts[0] + ':' + parts[1]
                    local_id = voice_index.get(time_short)

        if not local_id:
            still_failed += 1
            new_failed_items.append({**item, 'reason': 'local_id_not_found'})
            print(f"  ✗ {time_str} — 仍无法匹配 local_id", file=sys.stderr)
            continue

        text = reader.transcribe_voice(local_id, retries=retries)
        if text:
            # 在 JSON 的 raw_messages 里找到这条消息，更新内容
            for msg in messages:
                if msg['time'] == time_str and msg['sender'] == item['sender'] and msg['type'] == 'voice':
                    msg['content'] = text
                    msg['type'] = 'text'
                    success += 1
                    print(f"  ✓ {time_str}: {text[:60]}", file=sys.stderr)
                    break
        else:
            still_failed += 1
            new_failed_items.append({**item, 'local_id': local_id, 'reason': 'transcribe_failed'})
            print(f"  ✗ {time_str} — 转写仍失败（已重试 {retries} 次）", file=sys.stderr)

    print(f"\n📊 重跑结果: 成功 {success}, 仍失败 {still_failed}", file=sys.stderr)

    # 更新 JSON
    with open(json_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"✓ JSON 已更新: {json_file}")

    # 更新日志
    log_data['success'] += success
    log_data['failed'] = still_failed
    log_data['failed_items'] = new_failed_items
    with open(log_file, 'w', encoding='utf-8') as f:
        json.dump(log_data, f, ensure_ascii=False, indent=2)
    print(f"✓ 日志已更新: {log_file}")

    # 更新 Markdown
    if update_md:
        export_markdown(data, update_md)

    if still_failed > 0:
        print(f"\n💡 还有 {still_failed} 条失败，可再次重跑: python3 retry_transcribe.py --log {log_file} --json {json_file}")


def main():
    parser = argparse.ArgumentParser(
        description='从转写日志重跑失败的语音条目',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 查看日志
  python3 retry_transcribe.py --log report_transcribe_log.json --show

  # 重跑失败条目
  python3 retry_transcribe.py --log report_transcribe_log.json --json report.json

  # 重跑 + 更新 Markdown
  python3 retry_transcribe.py --log report_transcribe_log.json --json report.json --update-md report.md

  # 重跑前先刷新微信数据
  sudo vchat decrypt && python3 retry_transcribe.py --log report_transcribe_log.json --json report.json
        """
    )

    parser.add_argument('--log', required=True, help='转写日志文件路径')
    parser.add_argument('--json', help='要更新的 JSON 报告文件路径')
    parser.add_argument('--update-md', help='同步更新 Markdown 报告（可选）')
    parser.add_argument('--show', action='store_true', help='仅展示日志内容，不重跑')
    parser.add_argument('--retries', type=int, default=2, help='重跑时每条重试次数（默认 2）')

    args = parser.parse_args()

    if args.show:
        show_log(args.log)
        return

    if not args.json:
        print("✗ 重跑需要指定 --json 参数")
        sys.exit(1)

    retry_failed(args.log, args.json, update_md=args.update_md, retries=args.retries)


if __name__ == '__main__':
    main()