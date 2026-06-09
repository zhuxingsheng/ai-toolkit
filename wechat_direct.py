#!/usr/bin/env python3
"""
wechat_direct.py - 直接读取微信聊天记录（无需准备文件）

支持两种模式：
1. 通过 vchat CLI 直接读取微信数据库
2. 通过 MCP 工具读取（备选）

使用：
    python3 wechat_direct.py --group "投资讨论群" --days 1 --output report.json
    python3 wechat_direct.py --group "投资讨论群" --days 1 --export-csv chat.csv --export-md report.md
"""

import json
import subprocess
import sys
import re
import hashlib
from collections import defaultdict, Counter
from datetime import datetime, timedelta
from pathlib import Path
import argparse
import tempfile


class WechatReader:
    """通过 vchat CLI 读取微信聊天记录"""

    def __init__(self, group_name):
        self.group_name = group_name
        self._verify_vchat()

    def _verify_vchat(self):
        """检查 vchat 是否可用"""
        try:
            result = subprocess.run(
                ['vchat', '--version'],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode != 0:
                raise RuntimeError("vchat 版本查询失败")
        except FileNotFoundError:
            raise RuntimeError(
                "vchat CLI 未安装。请参考：\n"
                "  https://github.com/zhuxingsheng/vchat\n"
                "  或使用 --use-mcp 使用 MCP 备选方案"
            )

    def refresh_decrypt(self):
        """强制刷新微信数据解密（高风险操作，可能触发微信风控）

        ⚠️ 安全警告：
        此操作会 attach 到微信进程读取内存，微信 4.x 风控算法能检测到此行为，
        可能导致账号被限制登录。建议：
        - 仅在必要时手动运行一次 sudo vchat decrypt
        - 日常使用不要调用此方法
        - 参考：https://github.com/jackwener/wx-cli/issues/75
        """
        print("⚠️  即将执行高风险操作：attach 微信进程读取内存", file=sys.stderr)
        print("⚠️  微信 4.x 风控可能检测此行为，导致账号被限制", file=sys.stderr)
        print("⚠️  按 Ctrl+C 取消，或按 Enter 继续...", file=sys.stderr)
        try:
            input()
        except KeyboardInterrupt:
            print("\n✗ 已取消刷新", file=sys.stderr)
            return

        print("🔄 强制刷新微信数据...", file=sys.stderr)
        try:
            result = subprocess.run(
                ['sudo', '-n', 'wxrefresh'],
                capture_output=True,
                text=True,
                timeout=30
            )
            if result.returncode != 0:
                if 'password' in result.stderr.lower():
                    print("⚠ 需要配置 sudo NOPASSWD，跳过强制刷新（可能漏最近消息）", file=sys.stderr)
                else:
                    print(f"⚠ 刷新失败: {result.stderr[:200]}", file=sys.stderr)
            else:
                print("✓ 数据已刷新", file=sys.stderr)
        except subprocess.TimeoutExpired:
            print("⚠ 刷新超时，继续", file=sys.stderr)
        except Exception as e:
            print(f"⚠ 刷新异常: {e}", file=sys.stderr)

    def get_messages(self, count=5000, days=None, start_date=None, end_date=None):
        """
        获取聊天记录

        Args:
            count: 最多拉取条数
            days: 获取近 N 天的记录（None = 不过滤）
            start_date: 起始日期字符串，格式 YYYY-MM-DD（None = 不限制）
            end_date: 结束日期字符串，格式 YYYY-MM-DD（None = 不限制）

        Returns:
            list: [{'time': ..., 'sender': ..., 'content': ..., 'type': ...}, ...]
              按时间升序排列
        """
        print(f"📥 读取微信群: {self.group_name}", file=sys.stderr)

        try:
            # 不用 --asc：倒序拉取拿到最新数据，然后客户端排序
            # 原因：大群可能有上万条，--asc + -n 5000 只能拿到最旧的 5000 条
            # 倒序拉取则拿到最新的 5000 条，days/日期范围过滤才能生效
            cmd = ['vchat', 'history', self.group_name, '-n', str(count)]
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=120
            )

            if result.returncode != 0:
                raise RuntimeError(f"vchat 读取失败: {result.stderr[:500]}")

            messages = self._parse_vchat_output(result.stdout, days=days,
                                                start_date=start_date, end_date=end_date)

            # 按时间升序排序
            messages.sort(key=lambda m: m['time'])

            print(f"✓ 读取 {len(messages)} 条消息", file=sys.stderr)
            return messages

        except FileNotFoundError:
            raise RuntimeError("vchat 命令未找到")
        except subprocess.TimeoutExpired:
            raise RuntimeError("vchat 读取超时")

    def _parse_vchat_output(self, output, days=None, start_date=None, end_date=None):
        """解析 vchat history 输出

        vchat 实际输出格式（两种变体）:
          1. [2025-08-17 15:27] 白鹿国联民生证券18811290101: wxid_o8ke8wc43c4422:
          2. [2025-08-17 15:27] me: [系统]
          3. [2025-08-18 09:18] 花雾: 每一个字都认识

        特点:
          - 时间可能没有秒（HH:MM 或 HH:MM:SS）
          - 发言人后可能跟 wxid 二次冒号（sender: wxid_xxx:）
          - 消息内容可能跨行（续行不以 [ 开头）
          - 头部有群名和统计行
        """
        messages = []
        cutoff_time = None

        if days:
            cutoff_time = datetime.now() - timedelta(days=days)

        # 日期范围过滤
        start_dt = None
        end_dt = None
        if start_date:
            start_dt = datetime.strptime(start_date, '%Y-%m-%d')
        if end_date:
            end_dt = datetime.strptime(end_date, '%Y-%m-%d') + timedelta(days=1) - timedelta(seconds=1)

        # vchat 消息行正则：
        # [时间(可能没有秒)] 发言人: (可选 wxid_xxx:) 内容
        # 支持两种时间格式：YYYY-MM-DD HH:MM:SS 和 YYYY-MM-DD HH:MM
        line_re = re.compile(
            r'\[(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}(?:\:\d{2})?)\]\s+'
            r'([^:]+):\s*'
            r'(?:wxid_\w+:|[\w@.]+:)?\s*'   # 可选的 wxid 二次冒号
            r'(.*)'
        )

        # 头部行（非消息行）：群名统计等
        header_re = re.compile(r'^[^\[].*消息记录|^\s*$')

        current_msg = None

        for line in output.split('\n'):
            stripped = line.strip()
            if not stripped:
                continue

            # 跳过 vchat 头部行
            if header_re.match(stripped) and not stripped.startswith('['):
                continue

            # 尝试匹配消息行
            match = line_re.match(stripped)
            if match:
                # 先把上一条消息存入列表
                if current_msg:
                    self._finalize_message(current_msg, messages, cutoff_time, start_dt, end_dt)

                time_str, sender, content = match.groups()

                # 补齐时间格式（没有秒的加 :00）
                if time_str and len(time_str.split(':')) == 2 and ' ' in time_str:
                    # 格式 YYYY-MM-DD HH:MM → YYYY-MM-DD HH:MM:00
                    time_str = time_str + ':00'

                # 检测 wxid 行（sender 后面有 wxid，content 可能是空的）
                # 如果 sender 行的 content 是 wxid_xxx: 后续内容在下一行
                wxid_match = re.match(r'^wxid_\w+:?\s*(.*)', content)
                if wxid_match:
                    content = wxid_match.group(1)

                current_msg = {
                    'time': time_str,
                    'sender': sender.strip(),
                    'content': content.strip(),
                    '_raw_time': time_str,
                }
            else:
                # 续行：不以 [ 开头，属于上一条消息的内容
                if current_msg is not None:
                    existing = current_msg['content']
                    if existing:
                        current_msg['content'] = existing + '\n' + stripped
                    else:
                        current_msg['content'] = stripped

        # 存入最后一条消息
        if current_msg:
            self._finalize_message(current_msg, messages, cutoff_time, start_dt, end_dt)

        return messages

    def _finalize_message(self, msg, messages, cutoff_time, start_dt, end_dt):
        """将一条消息加入列表，同时做时间过滤和类型判断"""
        time_str = msg.get('_raw_time') or msg.get('time')

        try:
            msg_time = datetime.strptime(time_str, '%Y-%m-%d %H:%M:%S')
        except ValueError:
            return  # 时间解析失败，跳过

        if cutoff_time and msg_time < cutoff_time:
            return

        if start_dt and msg_time < start_dt:
            return

        if end_dt and msg_time > end_dt:
            return

        content = msg['content'].strip()

        # 判断消息类型
        msg_type = 'text'
        if '[语音]' in content or '[voice]' in content or '[语音][语音]' in content:
            msg_type = 'voice'
        elif content.startswith('[图片]') or content.startswith('[视频]') or content.startswith('[系统]'):
            msg_type = 'media'

        messages.append({
            'time': time_str,
            'sender': msg['sender'],
            'content': content,
            'type': msg_type
        })

    def get_voice_index(self):
        """通过 vchat voice-ls 获取语音索引（local_id → 时间戳 映射）

        Returns:
            dict: {时间戳字符串: local_id}  用于匹配消息中的语音
        """
        print(f"🎙️ 扫描语音索引...", file=sys.stderr)

        try:
            result = subprocess.run(
                ['vchat', 'voice-ls', self.group_name, '-n', '5000'],
                capture_output=True,
                text=True,
                timeout=30
            )

            if result.returncode != 0:
                print(f"⚠ 无法列举语音: {result.stderr[:200]}", file=sys.stderr)
                return {}

            # voice-ls 输出格式：
            #   local_id=12563  [2026-06-01 10:15]  98.3KB
            voice_re = re.compile(r'local_id=(\d+)\s+\[(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}(?:\:\d{2})?)\]')
            index = {}

            for line in result.stdout.split('\n'):
                match = voice_re.search(line)
                if match:
                    local_id = match.group(1)
                    time_str = match.group(2)
                    # 补齐秒（和消息时间格式统一）
                    if ' ' in time_str and len(time_str.split(':')) == 2:
                        time_str = time_str + ':00'
                    index[time_str] = local_id

            print(f"✓ 发现 {len(index)} 条语音索引", file=sys.stderr)
            return index

        except Exception as e:
            print(f"⚠ 获取语音索引失败: {e}", file=sys.stderr)
            return {}

    def transcribe_voice(self, local_id, retries=2):
        """转写单条语音消息，支持重试

        Args:
            local_id: 语音消息的 local_id
            retries: 失败后重试次数（默认 2）

        Returns:
            str: 转写文本，或 None（全部重试失败）
        """
        for attempt in range(1, retries + 2):  # 1次原始 + retries次重试
            try:
                result = subprocess.run(
                    ['vchat', 'voice-transcribe', self.group_name, '--local-id', str(local_id)],
                    capture_output=True,
                    text=True,
                    timeout=120
                )

                if result.returncode == 0 and result.stdout.strip():
                    return result.stdout.strip()

                if attempt <= retries:
                    print(f"    ↻ 重试 {attempt}/{retries} (local_id={local_id})", file=sys.stderr)

            except subprocess.TimeoutExpired:
                if attempt <= retries:
                    print(f"    ↻ 超时重试 {attempt}/{retries} (local_id={local_id})", file=sys.stderr)
            except Exception as e:
                if attempt <= retries:
                    print(f"    ↻ 异常重试 {attempt}/{retries} (local_id={local_id}, err={e})", file=sys.stderr)

        return None

    def transcribe_voices(self, messages, voice_index=None, retries=2, log_file=None):
        """批量转写消息中的语音，将 [语音] 替换为转写文本

        Args:
            messages: 消息列表（会被原地修改 content）
            voice_index: {时间戳: local_id} 映射，None 则自动获取
            retries: 每条语音失败后重试次数（默认 2）
            log_file: 转写日志文件路径，None 则不记录日志

        Returns:
            int: 成功转写的条数
        """
        voice_msgs = [m for m in messages if m['type'] == 'voice']
        if not voice_msgs:
            return 0

        print(f"🎙️ 开始转写 {len(voice_msgs)} 条语音...", file=sys.stderr)

        if voice_index is None:
            voice_index = self.get_voice_index()

        if not voice_index:
            print(f"⚠ 无法获取语音索引，跳过转写", file=sys.stderr)
            return 0

        success = 0
        failed_items = []  # 记录失败条目，用于日志和后续重跑

        for i, msg in enumerate(voice_msgs):
            # 用时间戳匹配 local_id
            local_id = voice_index.get(msg['time'])

            if not local_id:
                # 尝试去掉秒匹配（voice-ls 可能没有秒）
                parts = msg['time'].split(':')
                if len(parts) >= 2:
                    time_short = parts[0] + ':' + parts[1]
                    local_id = voice_index.get(time_short)

            if not local_id:
                failed_items.append({
                    'time': msg['time'],
                    'sender': msg['sender'],
                    'reason': 'local_id_not_found',
                    'content': msg['content']
                })
                print(f"  ✗ [{i+1}/{len(voice_msgs)}] {msg['time']} — 无法匹配 local_id", file=sys.stderr)
                continue

            text = self.transcribe_voice(local_id, retries=retries)
            if text:
                msg['content'] = text
                msg['type'] = 'text'
                success += 1
                print(f"  ✓ [{i+1}/{len(voice_msgs)}] {msg['time']}: {text[:60]}", file=sys.stderr)
            else:
                failed_items.append({
                    'time': msg['time'],
                    'sender': msg['sender'],
                    'local_id': local_id,
                    'reason': 'transcribe_failed',
                    'content': msg['content']
                })
                print(f"  ✗ [{i+1}/{len(voice_msgs)}] {msg['time']} — 转写失败（已重试 {retries} 次）", file=sys.stderr)

        failed = len(failed_items)
        print(f"🎙️ 转写完成: 成功 {success}, 失败 {failed}", file=sys.stderr)

        # 写入日志文件
        if log_file:
            log_data = {
                'group': self.group_name,
                'total_voice': len(voice_msgs),
                'success': success,
                'failed': failed,
                'failed_items': failed_items
            }
            with open(log_file, 'w', encoding='utf-8') as f:
                json.dump(log_data, f, ensure_ascii=False, indent=2)
            print(f"📝 转写日志已保存: {log_file}", file=sys.stderr)

            if failed_items:
                print(f"💡 可用日志重跑失败条目: python3 retry_transcribe.py --log {log_file}", file=sys.stderr)

        return success


class WechatDBReader:
    """直接从 vchat 解密的 SQLite 分片数据库读取微信聊天记录

    用于读取手机导入的旧数据（vchat CLI 不跨分片查询的历史数据）。
    数据分散在 message_0~message_6.db 中，每个分片存储不同时间段的消息。
    """

    # 微信消息类型映射
    MSG_TYPE_MAP = {
        1: 'text',       # 文字
        3: 'image',      # 图片
        34: 'voice',     # 语音
        43: 'video',     # 视频
        47: 'emoji',     # 表情
        49: 'link',      # 链接/文件/小程序等
        50: 'location',  # 位置
        10000: 'system', # 系统消息
        10002: 'system', # 系统消息（撤回等）
    }

    def __init__(self, group_name=None, group_username=None):
        """初始化数据库读取器

        Args:
            group_name: 微信群名称（如 "白鹿泉边"）
            group_username: 群的 userName（如 "19959354@chatroom"），优先使用
        """
        self.group_name = group_name or ''
        self.group_username = group_username
        self.data_dir = Path.home() / '.vchat' / 'data' / 'decrypted'
        self.contact_db = self.data_dir / 'contact' / 'contact.db'
        self.message_dir = self.data_dir / 'message'

        if not self.data_dir.exists():
            raise RuntimeError(f"vchat 数据目录不存在: {self.data_dir}\n请先运行: sudo vchat decrypt")

        # 如果没有 group_username，从 contact.db 查找
        if not self.group_username and self.group_name:
            self.group_username = self._find_group_username()

        if not self.group_username:
            raise RuntimeError(f"找不到群: {self.group_name}")

        # 计算消息表名的 MD5 hash
        self.table_hash = hashlib.md5(self.group_username.encode()).hexdigest()
        self.table_name = f'Msg_{self.table_hash}'

        # 加载 wxid → 昵称映射
        self.nickname_map = self._load_nicknames()

    def _find_group_username(self):
        """从 contact.db 查找群的 username"""
        import sqlite3
        try:
            conn = sqlite3.connect(str(self.contact_db))
            cursor = conn.execute(
                "SELECT username FROM contact WHERE nick_name = ?",
                (self.group_name,)
            )
            row = cursor.fetchone()
            conn.close()
            if row:
                return row[0]
            # 模糊匹配
            conn = sqlite3.connect(str(self.contact_db))
            cursor = conn.execute(
                "SELECT username FROM contact WHERE nick_name LIKE ?",
                (f'%{self.group_name}%',)
            )
            row = cursor.fetchone()
            conn.close()
            if row:
                return row[0]
            return None
        except Exception as e:
            raise RuntimeError(f"查找群名失败: {e}")

    def _load_nicknames(self):
        """从 contact.db 加载 wxid → 昵称映射"""
        import sqlite3
        nicknames = {}
        try:
            conn = sqlite3.connect(str(self.contact_db))
            cursor = conn.execute("SELECT username, nick_name FROM contact")
            for row in cursor:
                nicknames[row[0]] = row[1]
            # 也把 username 加进来（群成员可能用 wxid）
            cursor = conn.execute("SELECT username, nick_name FROM contact WHERE username LIKE 'wxid_%'")
            for row in cursor:
                nicknames[row[0]] = row[1]
            conn.close()
        except Exception:
            pass
        return nicknames

    def _find_message_shards(self):
        """找到包含该群消息表的所有分片数据库"""
        shards = []
        for db_file in sorted(self.message_dir.glob('message_*.db')):
            if db_file.name.startswith('biz_') or db_file.name.startswith('media_') or \
               db_file.name.startswith('message_fts') or db_file.name.startswith('message_resource'):
                continue
            import sqlite3
            try:
                conn = sqlite3.connect(str(db_file))
                cursor = conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
                    (self.table_name,)
                )
                if cursor.fetchone():
                    shards.append(db_file)
                conn.close()
            except Exception:
                continue
        return shards

    def get_messages(self, start_date=None, end_date=None, days=None):
        """从所有分片数据库读取消息

        Args:
            start_date: 起始日期字符串 YYYY-MM-DD
            end_date: 结束日期字符串 YYYY-MM-DD（含当天）
            days: 获取近 N 天

        Returns:
            list: 消息列表，按时间升序
        """
        import sqlite3

        # 计算时间范围
        start_ts = None
        end_ts = None
        if start_date:
            start_ts = int(datetime.strptime(start_date, '%Y-%m-%d').timestamp())
        if end_date:
            end_ts = int(datetime.strptime(end_date, '%Y-%m-%d').timestamp()) + 86399
        if days and not start_date and not end_date:
            start_ts = int((datetime.now() - timedelta(days=days)).timestamp())
            end_ts = int(datetime.now().timestamp())

        shards = self._find_message_shards()
        if not shards:
            raise RuntimeError(f"在数据库中找不到群 '{self.group_name}' 的消息表")

        print(f"📥 从 {len(shards)} 个数据库分片读取群: {self.group_name}", file=sys.stderr)

        # 先从所有分片的文字消息中统计 wxid 频率（用于推断语音消息的 sender）
        wxid_freq = Counter()
        for db_file in shards:
            try:
                conn = sqlite3.connect(str(db_file))
                where_sql = self._build_where_sql(start_ts, end_ts)
                cursor = conn.execute(
                    f'SELECT local_type, message_content FROM {self.table_name} '
                    f'{where_sql} AND local_type = 1'
                )
                for row in cursor:
                    msg_type, content = row
                    if isinstance(content, bytes):
                        continue
                    if content and ':' in content:
                        wxid = content.split(':', 1)[0].strip()
                        if wxid and not wxid.startswith('('):
                            wxid_freq[wxid] += 1
                conn.close()
            except Exception:
                continue

        # 对无法提取 sender 的消息，用最高频 wxid 作为默认 sender
        default_sender = wxid_freq.most_common(1)[0][0] if wxid_freq else 'unknown'
        print(f"  主要发言人: {self.nickname_map.get(default_sender, default_sender)} ({wxid_freq[default_sender]}条文字)", file=sys.stderr)

        all_messages = []

        for db_file in shards:
            try:
                conn = sqlite3.connect(str(db_file))

                # 构造查询
                where_sql = self._build_where_sql(start_ts, end_ts)

                cursor = conn.execute(
                    f'SELECT local_id, create_time, real_sender_id, local_type, message_content '
                    f'FROM {self.table_name} {where_sql} ORDER BY create_time ASC'
                )

                for row in cursor:
                    local_id, create_time, sender_id, msg_type, content = row

                    # content 可能是 bytes（语音等二进制消息），转为 str 或标记
                    if isinstance(content, bytes):
                        if msg_type == 34:
                            content = '[语音]'
                        elif msg_type == 3:
                            content = '[图片]'
                        elif msg_type == 43:
                            content = '[视频]'
                        else:
                            try:
                                content = content.decode('utf-8', errors='replace')
                            except Exception:
                                content = '[媒体]'

                    # content 为 None 时给空字符串
                    if content is None:
                        content = ''

                    # 转换时间戳
                    time_str = datetime.fromtimestamp(create_time).strftime('%Y-%m-%d %H:%M:%S')

                    # 解析 sender 和 content
                    sender = self._parse_sender(content, msg_type, default_sender)
                    parsed_content = self._parse_content(content, msg_type)

                    # 判断消息类型
                    type_str = self.MSG_TYPE_MAP.get(msg_type, 'media')

                    msg_dict = {
                        'time': time_str,
                        'sender': sender,
                        'content': parsed_content,
                        'type': type_str
                    }

                    # 保存 local_id 用于语音转写
                    if type_str == 'voice':
                        msg_dict['local_id'] = local_id

                    all_messages.append(msg_dict)

                conn.close()

            except Exception as e:
                print(f"⚠ 读取 {db_file.name} 失败: {e}", file=sys.stderr)

        print(f"✓ 读取 {len(all_messages)} 条消息", file=sys.stderr)
        return all_messages

    def transcribe_voices_from_db(self, messages, retries=2, log_file=None):
        """直接从数据库转写语音消息（绕过 vchat voice-ls）

        Args:
            messages: 消息列表（会被原地修改 content）
            retries: 每条语音失败后重试次数
            log_file: 转写日志文件路径

        Returns:
            int: 成功转写的条数
        """
        import sqlite3
        import io
        import wave
        from pathlib import Path

        voice_msgs = [m for m in messages if m.get('type') == 'voice' and m.get('local_id')]
        if not voice_msgs:
            print("📝 无语音消息需要转写", file=sys.stderr)
            return 0

        print(f"🎙️ 开始从数据库转写 {len(voice_msgs)} 条语音...", file=sys.stderr)

        # 尝试读取 media_0.db（可能损坏）或 recovered 版本
        media_db_path = Path.home() / '.vchat' / 'data' / 'decrypted' / 'message' / 'media_0.db'
        recovered_db_path = media_db_path.parent / 'media_0_recovered.db'

        db_path = None
        conn = None

        if media_db_path.exists():
            try:
                # 测试是否能读取
                test_conn = sqlite3.connect(str(media_db_path))
                test_conn.execute("SELECT COUNT(*) FROM VoiceInfo LIMIT 1")
                test_conn.close()
                db_path = media_db_path
                print(f"✓ 使用 media_0.db", file=sys.stderr)
            except Exception as e:
                print(f"⚠ media_0.db 无法读取: {e}", file=sys.stderr)

        if db_path is None and recovered_db_path.exists():
            db_path = recovered_db_path
            print(f"✓ 使用 media_0_recovered.db", file=sys.stderr)

        if db_path is None:
            print("✗ 无法找到可用的语音数据库", file=sys.stderr)
            return 0

        # 连接到数据库并获取 chat_name_id
        conn = sqlite3.connect(str(db_path))

        # 获取当前群组的 chat_name_id
        chat_name_id = None
        try:
            cursor = conn.execute(
                "SELECT rowid FROM Name2Id WHERE user_name = ?",
                (self.group_username,)
            )
            row = cursor.fetchone()
            if row:
                chat_name_id = row[0]
                print(f"✓ 群组 chat_name_id: {chat_name_id}", file=sys.stderr)
        except Exception as e:
            print(f"⚠ 无法获取 chat_name_id: {e}", file=sys.stderr)

        # 加载 SenseVoice 模型
        try:
            from funasr import AutoModel
            print("🔄 加载 SenseVoice 模型...", file=sys.stderr)
            print("   首次使用会下载模型文件，请耐心等待", file=sys.stderr)
            sensevoice_model = AutoModel(
                model="iic/SenseVoiceSmall",
                trust_remote_code=True,
            )
        except ImportError:
            print("✗ 缺少 funasr，安装: pip3 install funasr modelscope torchaudio", file=sys.stderr)
            return 0
        except Exception as e:
            print(f"✗ 加载 SenseVoice 模型失败: {e}", file=sys.stderr)
            return 0

        # 尝试加载 silk 解码器
        try:
            import pysilk
        except ImportError:
            print("✗ 缺少 pysilk，安装: pip3 install silk-python", file=sys.stderr)
            return 0

        success = 0
        failed = 0
        log_entries = []

        for i, msg in enumerate(voice_msgs):
            local_id = msg['local_id']
            time_str = msg['time']

            # 将消息时间转换为时间戳，用于精确匹配
            try:
                msg_timestamp = int(datetime.strptime(time_str, '%Y-%m-%d %H:%M:%S').timestamp())
            except:
                msg_timestamp = None

            # 尝试读取语音数据（精确匹配，避免张冠李戴）
            voice_data = None
            for attempt in range(retries + 1):
                try:
                    # 策略1：精确匹配（chat_name_id + local_id + create_time ±60秒）
                    if chat_name_id and msg_timestamp:
                        cursor = conn.execute(
                            "SELECT voice_data FROM VoiceInfo WHERE chat_name_id = ? AND local_id = ? AND ABS(create_time - ?) < 60",
                            (chat_name_id, local_id, msg_timestamp)
                        )
                        row = cursor.fetchone()
                        if row and row[0]:
                            voice_data = row[0]
                            break

                    # 策略2：放宽时间范围（chat_name_id + local_id + create_time ±1天）
                    if not voice_data and chat_name_id and msg_timestamp:
                        cursor = conn.execute(
                            "SELECT voice_data FROM VoiceInfo WHERE chat_name_id = ? AND local_id = ? AND ABS(create_time - ?) < 86400",
                            (chat_name_id, local_id, msg_timestamp)
                        )
                        row = cursor.fetchone()
                        if row and row[0]:
                            voice_data = row[0]
                            break

                except Exception as e:
                    if attempt < retries:
                        continue

            if not voice_data:
                failed += 1
                log_entries.append({
                    'time': time_str,
                    'local_id': local_id,
                    'status': 'failed',
                    'reason': 'voice_data not found in database'
                })
                if (i + 1) % 10 == 0:
                    print(f"  [{i+1}/{len(voice_msgs)}] {time_str} - 数据库中无语音数据", file=sys.stderr)
                continue

            # 解码 SILK 并转写
            try:
                # SILK 解码
                if voice_data[:10] == b"\x02#!SILK_V3":
                    payload = voice_data
                elif voice_data[:1] == b"\x02":
                    payload = voice_data[1:]
                else:
                    payload = voice_data

                src = io.BytesIO(payload)
                dst = io.BytesIO()
                pysilk.decode(src, dst, 24000)
                pcm = dst.getvalue()

                # 写入临时 WAV 文件
                temp_wav = Path(tempfile.gettempdir()) / f"voice_{local_id}.wav"
                with wave.open(str(temp_wav), "wb") as w:
                    w.setnchannels(1)
                    w.setsampwidth(2)
                    w.setframerate(24000)
                    w.writeframes(pcm)

                # SenseVoice 转写
                result = sensevoice_model.generate(
                    input=str(temp_wav),
                    cache={},
                    language="zh",
                    use_itn=True,
                )
                text = result[0]["text"].strip()

                # 清理 SenseVoice 标签前缀
                import re
                text = re.sub(r'<\|[^|]*\|>', '', text).strip()

                # 清理临时文件
                temp_wav.unlink(missing_ok=True)

                if text:
                    msg['content'] = text
                    msg['type'] = 'text'
                    success += 1
                    log_entries.append({
                        'time': time_str,
                        'local_id': local_id,
                        'status': 'success',
                        'text': text
                    })
                    if (i + 1) % 10 == 0 or i == 0:
                        print(f"  ✓ [{i+1}/{len(voice_msgs)}] {time_str}: {text[:50]}", file=sys.stderr)
                else:
                    failed += 1
                    log_entries.append({
                        'time': time_str,
                        'local_id': local_id,
                        'status': 'failed',
                        'reason': 'sensevoice returned empty text'
                    })

            except Exception as e:
                failed += 1
                log_entries.append({
                    'time': time_str,
                    'local_id': local_id,
                    'status': 'failed',
                    'reason': str(e)
                })
                if (i + 1) % 10 == 0:
                    print(f"  ✗ [{i+1}/{len(voice_msgs)}] {time_str} - {e}", file=sys.stderr)

        conn.close()

        print(f"🎙️ 转写完成: 成功 {success}, 失败 {failed}", file=sys.stderr)

        # 写入日志
        if log_file:
            log_data = {
                'total': len(voice_msgs),
                'success': success,
                'failed': failed,
                'entries': log_entries
            }
            with open(log_file, 'w', encoding='utf-8') as f:
                json.dump(log_data, f, ensure_ascii=False, indent=2)
            print(f"📝 转写日志已保存: {log_file}", file=sys.stderr)

        return success

    def _build_where_sql(self, start_ts, end_ts):
        """构造 WHERE SQL"""
        clauses = []
        if start_ts:
            clauses.append(f'create_time >= {start_ts}')
        if end_ts:
            clauses.append(f'create_time <= {end_ts}')
        return 'WHERE ' + ' AND '.join(clauses) if clauses else ''

    def _parse_sender(self, content, msg_type, default_sender='unknown'):
        """从 message_content 提取发送者昵称

        Args:
            content: 消息内容（str）
            msg_type: 消息类型（34=语音等无法提取 sender 的类型）
            default_sender: 无法提取时的默认 sender（按文字消息频率推断）
        """
        # 语音/图片等消息 content 被标记替换，无法提取 wxid → 用 default_sender
        if msg_type in (34, 3, 43) or content.startswith('['):
            return self.nickname_map.get(default_sender, default_sender)

        # 文字消息: "wxid_xxx:\n实际内容" 或 "yuan717368:\n内容"
        if content and ':' in content:
            wxid_part = content.split(':', 1)[0].strip()
            # 跳过乱码 wxid（以括号开头）
            if wxid_part.startswith('(') or len(wxid_part) < 3:
                return self.nickname_map.get(default_sender, default_sender)
            # 尝试从昵称映射查找
            if wxid_part in self.nickname_map:
                return self.nickname_map[wxid_part]
            return wxid_part

    def _parse_content(self, content, msg_type):
        """从 message_content 提取实际内容"""
        if not content:
            return ''

        # 文字消息: "wxid_xxx:\n内容" 或 "yuan717368:\n内容"
        # 去掉 wxid 前缀
        if msg_type == 1 and ':' in content:
            parts = content.split(':', 1)
            if len(parts) > 1:
                return parts[1].strip()

        # 语音消息: content 是加密数据，用标记代替
        if msg_type == 34:
            return '[语音]'

        # 图片
        if msg_type == 3:
            return '[图片]'

        # 视频
        if msg_type == 43:
            return '[视频]'

        # 系统消息
        if msg_type in (10000, 10002):
            # 系统消息可能包含有用信息
            if content and ':' in content:
                return content.split(':', 1)[-1].strip()
            return content or '[系统]'

        # 其他类型
        return content


def extract_stats(messages):
    """提取统计数据"""
    total = len(messages)
    text_count = sum(1 for m in messages if m['type'] == 'text')
    voice_count = sum(1 for m in messages if m['type'] == 'voice')

    sender_counts = Counter(m['sender'] for m in messages)

    if sender_counts:
        lead_speaker_name, lead_count = sender_counts.most_common(1)[0]
        lead_percentage = int(lead_count / total * 100) if total > 0 else 0
    else:
        lead_speaker_name = "N/A"
        lead_count = 0
        lead_percentage = 0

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


def generate_report(messages, custom_keywords=None):
    """生成完整报告数据"""
    if not messages:
        print("警告：没有读取到消息", file=sys.stderr)
        return None

    stats = extract_stats(messages)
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


def export_csv(data, csv_file):
    """导出为 CSV"""
    import csv

    messages = data.get('raw_messages', [])

    try:
        with open(csv_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(
                f,
                fieldnames=['time', 'sender', 'content', 'type'],
                extrasaction='ignore'
            )
            writer.writeheader()
            writer.writerows(messages)

        print(f"✓ CSV 已导出: {csv_file}", file=sys.stderr)

    except IOError as e:
        print(f"✗ 无法写入 CSV: {e}", file=sys.stderr)


def export_markdown(data, md_file):
    """导出为 Markdown"""
    stats = data.get('stats', {})
    messages = data.get('raw_messages', [])
    leaderboard = data.get('leaderboard', [])
    heatmap = data.get('heatmap', [])

    try:
        with open(md_file, 'w', encoding='utf-8') as f:
            f.write("# 微信聊天记录报告\n\n")

            if messages:
                first_time = messages[0]['time']
                last_time = messages[-1]['time']
                f.write(f"📅 **时间范围**: {first_time} ~ {last_time}\n\n")

            # 统计信息
            f.write("## 📊 统计信息\n\n")
            f.write("| 指标 | 数值 |\n")
            f.write("|------|------|\n")
            f.write(f"| 总消息数 | {stats.get('total_messages', 0)} |\n")
            f.write(f"| 文字消息 | {stats.get('text_messages', 0)} |\n")
            f.write(f"| 语音消息 | {stats.get('voice_messages', 0)} |\n")
            f.write(f"| 活跃天数 | {stats.get('active_days', 0)} |\n")
            f.write(f"| 主要发言人 | {stats.get('lead_speaker_name', 'N/A')} |\n")
            f.write(f"| 主要发言人占比 | {stats.get('lead_speaker_percentage', 0)}% |\n\n")

            # 发言排行榜
            if leaderboard:
                f.write("## 🏆 发言排行榜\n\n")
                for item in leaderboard:
                    medal = ["🥇", "🥈", "🥉"][item['rank'] - 1] if item['rank'] <= 3 else f"#{item['rank']}"
                    f.write(f"{medal} **{item['name']}** — {item['count']} 条 ({item['percentage']}%)\n")
                f.write("\n")

            # 热词
            if heatmap:
                f.write("## 🔥 热门话题\n\n")
                for heat in heatmap:
                    f.write(f"- **{heat['name']}** — {heat['count']} 次\n")
                f.write("\n")

            # 完整记录
            f.write(f"## 💬 完整聊天记录\n\n共 {len(messages)} 条消息\n\n")

            current_date = None
            for msg in messages:
                time = msg['time']
                date_part = time.split()[0]

                if date_part != current_date:
                    current_date = date_part
                    f.write(f"### 📅 {current_date}\n\n")

                sender = msg['sender']
                content = msg['content']
                msg_type = msg.get('type', 'text')

                type_icon = "🎤" if msg_type == "voice" else "💬"
                f.write(f"{type_icon} **{sender}** `{time}`\n")
                f.write(f"> {content}\n\n")

        print(f"✓ Markdown 已导出: {md_file}", file=sys.stderr)

    except IOError as e:
        print(f"✗ 无法写入 Markdown: {e}", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(
        description='直接读取微信群聊天记录并分析',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  python3 wechat_direct.py --group "投资讨论群" --days 1 --output report.json
  python3 wechat_direct.py --group "投资讨论群" --days 1 --export-csv chat.csv
  python3 wechat_direct.py --group "投资讨论群" --days 7 --export-md report.md
  python3 wechat_direct.py --group "投资讨论群" --all-time --output full_report.json
  python3 wechat_direct.py --group "大群名" --start-date 2026-01-01 --end-date 2026-01-31 --output seg_01.json
        """
    )

    parser.add_argument('--group', required=True, help='微信群名称')
    parser.add_argument('--days', type=int, default=1, help='获取近 N 天记录（默认 1）')
    parser.add_argument('--all-time', action='store_true', help='获取全部历史记录')
    parser.add_argument('--start-date', help='起始日期，格式 YYYY-MM-DD（分段拉取）')
    parser.add_argument('--end-date', help='结束日期，格式 YYYY-MM-DD（分段拉取，含当天）')
    parser.add_argument('--count', type=int, default=5000, help='最多读取条数（默认 5000）')
    parser.add_argument('--output', help='输出 JSON 文件路径')
    parser.add_argument('--export-csv', help='导出为 CSV 文件')
    parser.add_argument('--export-md', help='导出为 Markdown 文件')
    parser.add_argument('--keywords', help='自定义关键词，逗号分隔')
    parser.add_argument('--refresh', action='store_true',
                        help='⚠️ 高风险：强制刷新微信数据（会 attach 进程，可能触发风控）')
    parser.add_argument('--transcribe', action='store_true', help='转写语音消息为文字')
    parser.add_argument('--transcribe-retries', type=int, default=2, help='语音转写失败重试次数（默认 2）')
    parser.add_argument('--transcribe-log', help='转写日志文件路径（记录失败条目，方便后续重跑）')
    parser.add_argument('--use-db', action='store_true', help='直接从 vchat 解密的 SQLite 数据库读取（读取手机导入的旧数据）')
    parser.add_argument('--format', default='md', help='输出格式: md/json/csv/all（默认 md）')

    args = parser.parse_args()

    try:
        # 选择数据源：--use-db 直接从 SQLite 读取，否则通过 vchat CLI
        if args.use_db:
            db_reader = WechatDBReader(group_name=args.group)
            if args.start_date or args.end_date:
                start_date = args.start_date if args.start_date else None
                end_date = args.end_date if args.end_date else None
                messages = db_reader.get_messages(start_date=start_date, end_date=end_date)
            elif args.all_time:
                messages = db_reader.get_messages()
            else:
                messages = db_reader.get_messages(days=args.days)
        else:
            reader = WechatReader(args.group)

            # Step 0: 强制刷新（仅在明确指定时执行，默认跳过以保证安全）
            if args.refresh:
                reader.refresh_decrypt()

            # Step 1: 确定时间范围并获取聊天记录
            # 优先级: --start-date + --end-date > --days > --all-time
            if args.start_date or args.end_date:
                start_date = args.start_date if args.start_date else None
                end_date = args.end_date if args.end_date else None
                messages = reader.get_messages(count=args.count, start_date=start_date, end_date=end_date)
            elif args.all_time:
                messages = reader.get_messages(count=args.count, days=None)
            else:
                messages = reader.get_messages(count=args.count, days=args.days)

        if not messages:
            print("✗ 没有读取到任何消息")
            sys.exit(1)

        # 根据消息时间范围生成日期标签，用于默认文件名和日志文件名
        # 格式: report-20260520-20260527.json
        if messages:
            first_date = messages[0]['time'].split()[0].replace('-', '')
            last_date = messages[-1]['time'].split()[0].replace('-', '')
            date_tag = f"{first_date}-{last_date}"
        else:
            date_tag = datetime.now().strftime('%Y%m%d')

        # Step 2: 转写语音（如果指定 --transcribe）
        if args.transcribe:
            transcribe_log = args.transcribe_log
            if not transcribe_log:
                # 自动生成日志路径，带日期标签
                if args.output:
                    base = args.output.rsplit('.', 1)[0]
                    transcribe_log = base + '_transcribe_log.json'
                else:
                    transcribe_log = f"transcribe_log-{date_tag}.json"

            # 根据数据来源选择转写方法
            if args.use_db:
                # --use-db 模式：直接从数据库读取语音数据
                db_reader.transcribe_voices_from_db(messages, retries=args.transcribe_retries, log_file=transcribe_log)
            else:
                # vchat 模式：通过 vchat CLI 转写
                transcribe_reader = WechatReader(args.group)
                transcribe_reader.transcribe_voices(messages, retries=args.transcribe_retries, log_file=transcribe_log)

        # 生成报告
        custom_keywords = None
        if args.keywords:
            custom_keywords = [k.strip() for k in args.keywords.split(',')]

        data = generate_report(messages, custom_keywords)

        if not data:
            print("✗ 报告生成失败")
            sys.exit(1)

        # 确定导出格式
        if args.format == 'all':
            # 生成所有格式
            if not args.output:
                args.output = f"report-{date_tag}.json"
            if not args.export_csv:
                args.export_csv = f"report-{date_tag}.csv"
            if not args.export_md:
                args.export_md = f"report-{date_tag}.md"
        elif args.format == 'json':
            # 仅 JSON
            if not args.output:
                args.output = f"report-{date_tag}.json"
        elif args.format == 'csv':
            # 仅 CSV
            if not args.export_csv:
                args.export_csv = f"report-{date_tag}.csv"
        elif args.format == 'md':
            # 仅 Markdown（默认）
            if not args.export_md:
                args.export_md = f"report-{date_tag}.md"

        # 输出 JSON
        if args.output:
            with open(args.output, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            print(f"✓ JSON 已保存: {args.output}")

        # 导出 CSV
        if args.export_csv:
            export_csv(data, args.export_csv)

        # 导出 Markdown
        if args.export_md:
            export_markdown(data, args.export_md)

        # 打印统计
        print(f"\n📊 快速统计:")
        print(f"  总消息: {data['stats']['total_messages']}")
        print(f"  活跃天: {data['stats']['active_days']}")
        print(f"  主要发言人: {data['stats']['lead_speaker_name']} ({data['stats']['lead_speaker_percentage']}%)")

    except RuntimeError as e:
        print(f"✗ 错误: {e}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n✗ 已中断", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"✗ 异常: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc(file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
