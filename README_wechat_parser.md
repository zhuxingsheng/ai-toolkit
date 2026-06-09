# 微信聊天记录解析工具 - 完整使用指南

## 📋 概述

这是一套从 `group-daily` skill 提取的微信聊天记录解析工具，支持：
- ✅ 文本聊天记录解析
- ✅ 语音消息转文字（OpenAI Whisper）
- ✅ 统计分析（发言排行、热词热股）
- ✅ 完整聊天记录导出（JSON、CSV、Markdown）

---

## 🚀 快速开始

### 1. 环境准备

#### 依赖安装
```bash
# Python 3.7+
python3 --version

# 安装 Whisper（用于语音转写）
pip3 install openai-whisper --break-system-packages

# 或通过 Homebrew（macOS）
brew install openai-whisper
```

#### 验证安装
```bash
whisper --version
python3 wechat_parser.py --help
```

### 2. 基础用法

#### 步骤 A: 准备聊天记录文件

聊天记录格式必须为：
```
[时间] 发言人: 内容
[2026-05-20 10:30:45] 张三: 今天芯片板块很强
[2026-05-20 10:31:12] 李四: 是的，看多了中国卫星
[2026-05-20 10:32:30] 王五: 我在用宁波战法分析
```

**支持的时间格式：**
- `[2026-05-20 10:30:45]`
- `[05-20 10:30:45]`
- `[2026/05/20 10:30:45]`

#### 步骤 B: 运行解析

```bash
# 最简单的用法
python3 wechat_parser.py \
  --chat-log chat.txt \
  --output report.json
```

输出示例：
```json
{
  "stats": {
    "total_messages": 256,
    "text_messages": 256,
    "voice_messages": 0,
    "lead_speaker_name": "张三",
    "lead_speaker_messages": 78,
    "lead_speaker_percentage": 30,
    "active_days": 5
  },
  "leaderboard": [
    {
      "rank": 1,
      "name": "张三",
      "count": 78,
      "percentage": 30
    }
  ],
  "heatmap": [...],
  "quotes": [...],
  "daily_activity": [...],
  "raw_messages": [...]
}
```

---

## 🎙️ 语音转文字工作流

### 完整流程

```
微信群 → 导出语音消息 → 解码为 WAV → Whisper 转写 → 合并到聊天记录
```

### 前置条件

需要已解码的 WAV 文件（通常由微信导出工具生成），存放在目录中。

文件名格式必须为：
```
<chatroom_id>_<YYYYMMDD>_<HHMMSS>_<local_id>.wav
# 例: 57093713457@chatroom_20260520_103045_11239.wav
```

### 使用方法

#### 方法 1: 直接调用 Whisper 脚本

```bash
python3 transcribe_voices.py \
  --wav-dir ~/Projects/wechat-decrypt/decoded_voices/ \
  --filter "57093713457@chatroom" \
  --out voices_output.json \
  --model base \
  --language zh \
  --min-duration 3
```

**参数说明：**

| 参数 | 说明 | 默认值 | 备注 |
|------|------|--------|------|
| `--wav-dir` | WAV 文件所在目录 | 必需 | 绝对或相对路径 |
| `--filter` | 文件名过滤（群 ID） | 空 | 只处理包含此字符串的文件 |
| `--out` | 输出 JSON 路径 | 必需 | 存放转写结果 |
| `--model` | Whisper 模型 | `base` | `tiny`/`base`/`small`/`medium`，越大越准确越慢 |
| `--language` | 语言 | `zh` | 中文用 `zh`，英文用 `en` |
| `--min-duration` | 最短时长(秒) | `3` | 短于此值的语音跳过 |
| `--max-files` | 最多处理文件数 | `200` | 限制处理数量 |

**输出示例：**
```json
{
  "11239": {
    "time": "2026-05-20 10:30:45",
    "duration_s": 8.5,
    "text": "今天芯片板块表现很强势，尤其是中国卫星这样的龙头"
  },
  "11240": {
    "time": "2026-05-20 10:31:12",
    "duration_s": 5.2,
    "text": "对，我在用宁波战法分析这个走势"
  }
}
```

#### 方法 2: 集成到聊天记录

```bash
# Step 1: 转写语音
python3 transcribe_voices.py \
  --wav-dir ~/Projects/wechat-decrypt/decoded_voices/ \
  --filter "57093713457@chatroom" \
  --out voices.json \
  --model base

# Step 2: 用语音内容重新生成聊天记录
# （需要手工编辑原聊天记录文件，或调用 merge_voices_to_chat.py）
```

### Whisper 模型选择

| 模型 | 大小 | 速度 | 准确度 | 推荐场景 |
|------|------|------|--------|----------|
| `tiny` | 39MB | ⚡⚡⚡ | ⭐⭐ | 快速测试 |
| `base` | 139MB | ⚡⚡ | ⭐⭐⭐ | **平衡推荐** |
| `small` | 466MB | ⚡ | ⭐⭐⭐⭐ | 高准确度需求 |
| `medium` | 1.5GB | 🐢 | ⭐⭐⭐⭐⭐ | 专业转写 |

### 缓存机制

- Whisper 转写结果自动缓存在 `~/.claude/skills/group-daily/voice_cache.json`
- 同一文件不会重复转写（基于文件签名）
- 可安全中断，再次运行会从断点继续

---

## 📊 高级用法

### 自定义关键词热词

```bash
python3 wechat_parser.py \
  --chat-log chat.txt \
  --output report.json \
  --keywords "芯片,人工智能,ETF,宁波战法"
```

### 指定主要发言人

```bash
python3 wechat_parser.py \
  --chat-log chat.txt \
  --output report.json \
  --lead-speaker "张三"
```

### 组合使用

```bash
python3 wechat_parser.py \
  --chat-log chat.txt \
  --output report.json \
  --lead-speaker "张三" \
  --keywords "芯片,半导体,宁波战法"
```

---

## 💾 完整记录导出

### JSON 导出（已支持）

脚本默认输出 JSON 格式，包含完整的原始消息记录：

```bash
python3 wechat_parser.py \
  --chat-log chat.txt \
  --output report.json
```

查看完整记录：
```bash
cat report.json | jq '.raw_messages' | head -50
```

### CSV 导出

创建 `export_csv.py`：

```python
import json
import csv
import sys

def json_to_csv(json_file, csv_file):
    with open(json_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    messages = data.get('raw_messages', [])
    
    with open(csv_file, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=['time', 'sender', 'content', 'type'])
        writer.writeheader()
        writer.writerows(messages)
    
    print(f"✓ 已导出 {len(messages)} 条消息到 {csv_file}")

if __name__ == '__main__':
    json_to_csv(sys.argv[1], sys.argv[2])
```

使用：
```bash
python3 export_csv.py report.json chat_export.csv
```

### Markdown 导出

创建 `export_markdown.py`：

```python
import json
import sys
from datetime import datetime

def json_to_markdown(json_file, md_file):
    with open(json_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    stats = data['stats']
    messages = data.get('raw_messages', [])
    
    with open(md_file, 'w', encoding='utf-8') as f:
        f.write("# 聊天记录导出\n\n")
        
        # 统计信息
        f.write("## 📊 统计信息\n\n")
        f.write(f"- **总消息数**: {stats['total_messages']}\n")
        f.write(f"- **活跃天数**: {stats['active_days']}\n")
        f.write(f"- **主要发言人**: {stats['lead_speaker_name']} ({stats['lead_speaker_percentage']}%)\n\n")
        
        # 发言排行
        f.write("## 🏆 发言排行榜\n\n")
        for rank_item in data['leaderboard']:
            f.write(f"{rank_item['rank']}. **{rank_item['name']}** — {rank_item['count']} 条 ({rank_item['percentage']}%)\n")
        
        f.write("\n")
        
        # 热词
        if data['heatmap']:
            f.write("## 🔥 热门话题\n\n")
            for heat in data['heatmap']:
                f.write(f"- `{heat['name']}` — {heat['count']} 次\n")
            f.write("\n")
        
        # 完整聊天记录
        f.write("## 💬 完整聊天记录\n\n")
        for msg in messages:
            f.write(f"**{msg['sender']}** `{msg['time']}` \n")
            f.write(f"> {msg['content']}\n\n")
    
    print(f"✓ 已导出 {len(messages)} 条消息到 {md_file}")

if __name__ == '__main__':
    json_to_markdown(sys.argv[1], sys.argv[2])
```

使用：
```bash
python3 export_markdown.py report.json chat_export.md
```

---

## 🔧 故障排除

### 问题 1: 聊天记录无法解析

**症状**：输出 `警告：没有解析到消息`

**原因**：聊天记录格式不符合 `[时间] 发言人: 内容`

**解决**：
```bash
# 检查格式
head -5 chat.txt

# 应该看到：
# [2026-05-20 10:30:45] 张三: 内容...

# 如果格式不对，编辑 wechat_parser.py 中的正则表达式
# 第 25 行：match = re.match(r'\[([^\]]+)\]\s+([^:]+):\s*(.*)', line)
```

### 问题 2: Whisper 未安装

**症状**：`whisper CLI not found`

**解决**：
```bash
pip3 install openai-whisper --break-system-packages
# 或
brew install openai-whisper  # macOS
```

### 问题 3: 语音文件无法识别

**症状**：`跳过（文件名格式不识别）`

**原因**：WAV 文件名不符合 `<chatroom>_<YYYYMMDD>_<HHMMSS>_<id>.wav` 格式

**解决**：检查文件名，确保包含日期时间和 local_id

```bash
# 检查当前文件名
ls ~/Projects/wechat-decrypt/decoded_voices/ | head -5

# 需要看到类似：
# 57093713457@chatroom_20260520_103045_11239.wav
```

### 问题 4: 转写速度慢

**症状**：处理 100+ 个语音文件需要很长时间

**原因**：使用了大模型（small/medium）

**解决**：
```bash
# 改用 base 模型（默认）
python3 transcribe_voices.py \
  --wav-dir ~/Projects/wechat-decrypt/decoded_voices/ \
  --model base  # 改这里

# 或限制文件数量
python3 transcribe_voices.py \
  --wav-dir ~/Projects/wechat-decrypt/decoded_voices/ \
  --max-files 50  # 只处理前 50 个
```

---

## 📝 数据结构参考

### 完整 JSON 输出格式

```json
{
  "stats": {
    "total_messages": 256,
    "text_messages": 240,
    "voice_messages": 16,
    "lead_speaker_name": "张三",
    "lead_speaker_messages": 78,
    "lead_speaker_percentage": 30,
    "active_days": 5
  },
  "leaderboard": [
    {
      "rank": 1,
      "name": "张三",
      "count": 78,
      "breakdown": "文字78",
      "percentage": 30
    }
  ],
  "heatmap": [
    {
      "name": "芯片",
      "count": 45,
      "category": "热门话题",
      "color": "accent"
    }
  ],
  "quotes": [
    {
      "text": "今天芯片板块表现很强势",
      "who": "张三",
      "date": "2026-05-20",
      "tag": "观点分享"
    }
  ],
  "daily_activity": [
    {
      "date": "2026-05-20",
      "count": 52
    }
  ],
  "raw_messages": [
    {
      "time": "2026-05-20 10:30:45",
      "sender": "张三",
      "content": "今天芯片板块很强",
      "type": "text"
    }
  ]
}
```

---

## 📦 工作流集成示例

### 完整的每日报告生成流程

```bash
#!/bin/bash
# daily_report.sh

GROUP_NAME="我的投资群"
CHAT_FILE="/tmp/chat_$(date +%Y%m%d).txt"
WAV_DIR="$HOME/Projects/wechat-decrypt/decoded_voices"
OUTPUT_DIR="$HOME/Desktop"

echo "🔄 步骤 1: 获取聊天记录（手工或 API）"
# 这里应该有从微信导出聊天记录的逻辑
cp ~/Downloads/chat_export.txt "$CHAT_FILE"

echo "🔄 步骤 2: 转写语音（如果有）"
python3 transcribe_voices.py \
  --wav-dir "$WAV_DIR" \
  --filter "$GROUP_NAME" \
  --out /tmp/voices.json \
  --model base

echo "🔄 步骤 3: 合并语音到聊天记录"
# TODO: 实现合并逻辑

echo "🔄 步骤 4: 解析和生成报告"
python3 wechat_parser.py \
  --chat-log "$CHAT_FILE" \
  --output "$OUTPUT_DIR/report_$(date +%Y%m%d).json"

echo "✅ 完成！输出到 $OUTPUT_DIR"
```

---

## 🎯 常见使用场景

### 场景 1: 投资群每日复盘

```bash
python3 wechat_parser.py \
  --chat-log today_chat.txt \
  --output today_report.json \
  --keywords "芯片,半导体,人工智能,宁波战法"
```

### 场景 2: 跟踪特定发言人观点

```bash
python3 wechat_parser.py \
  --chat-log chat.txt \
  --output expert_analysis.json \
  --lead-speaker "白鹿"
```

### 场景 3: 导出完整记录用于存档

```bash
python3 wechat_parser.py \
  --chat-log chat.txt \
  --output archive.json

python3 export_markdown.py archive.json archive.md
python3 export_csv.py archive.json archive.csv
```

---

## 📄 许可证

提取自 `group-daily` skill，遵循原项目许可证。

## 🤝 贡献

欢迎提交 Issue 和 Pull Request！

