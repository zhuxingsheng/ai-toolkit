# 微信直读工具 - 实时解析群聊天记录

## 📋 概述

**wechat_direct.py** 是完全直接读取微信数据的工具，无需手动导出聊天记录文件。

核心特点：
- ✅ 零文件准备 — 直接读取微信数据库
- ✅ 实时数据 — 基于最新解密的微信消息  
- ✅ 支持语音转写 — 集成 vchat 语音转写
- ✅ 多格式导出 — JSON/CSV/Markdown 一条命令搞定

---

## 🚀 前置要求

### 1. 安装 vchat CLI

这是必需的微信数据访问工具：

```bash
# 通过 GitHub 克隆安装
git clone https://github.com/zhuxingsheng/vchat ~/.vchat-repo
cd ~/.vchat-repo
pip3 install -e .

# 或通过 Homebrew（如果维护者发布了）
brew install vchat
```

验证安装：
```bash
vchat --version
```

### 2. 配置微信解密权限（可选，但推荐）

为了让脚本无密码运行 `sudo wxrefresh`（强制刷新微信数据），需要配置 NOPASSWD：

```bash
# 编辑 sudoers
sudo visudo

# 添加这一行（替换 your_username）
your_username ALL=(ALL) NOPASSWD: /usr/local/bin/wxrefresh
```

详见：`~/.vchat-repo/references/wxrefresh-setup.md`

### 3. 确保微信在运行

vchat 读取微信需要微信主进程激活。确保微信开着：

```bash
ps aux | grep WeChat
# 应该能看到 WeChat 进程
```

---

## 💡 快速开始

### 最简单的用法（只输出到控制台）

```bash
python3 wechat_direct.py --group "投资讨论群" --days 1
```

输出示例：
```
🔄 强制刷新微信数据...
✓ 数据已刷新
📥 读取微信群: 投资讨论群
✓ 读取 256 条消息

📊 快速统计:
  总消息: 256
  活跃天: 1
  主要发言人: 张三 (30%)
```

### 生成 JSON 报告

```bash
python3 wechat_direct.py --group "投资讨论群" --days 1 --output report.json
```

输出包含：
- `stats` — 统计数据
- `leaderboard` — 发言排行榜
- `heatmap` — 热词热股
- `quotes` — 精彩观点
- `daily_activity` — 每日活跃度
- `raw_messages` — **完整聊天记录**

### 导出为 CSV（用于 Excel）

```bash
python3 wechat_direct.py --group "投资讨论群" --days 1 --export-csv chat.csv
```

生成的 CSV 可直接在 Excel 中打开，包含：
- time（时间）
- sender（发言人）
- content（内容）
- type（类型：text/voice）

### 导出为 Markdown（用于分享/存档）

```bash
python3 wechat_direct.py --group "投资讨论群" --days 1 --export-md report.md
```

生成美化的 Markdown 报告，包含统计表、排行榜、热词、完整记录。

### 组合导出（一条命令出所有格式）

```bash
python3 wechat_direct.py \
  --group "投资讨论群" \
  --days 1 \
  --output report.json \
  --export-csv chat.csv \
  --export-md report.md \
  --keywords "芯片,人工智能,ETF"
```

---

## 📖 完整参数说明

```bash
python3 wechat_direct.py --help
```

### 必需参数

| 参数 | 说明 | 示例 |
|------|------|------|
| `--group` | 微信群名称 | `--group "投资讨论群"` |

### 时间范围参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--days N` | 获取近 N 天记录 | `1` |
| `--all-time` | 获取全部历史记录 | 不指定则按 days |
| `--count N` | 最多读取条数 | `5000` |

### 输出参数

| 参数 | 说明 | 示例 |
|------|------|------|
| `--output` | 输出 JSON 文件路径 | `--output report.json` |
| `--export-csv` | 导出 CSV 文件 | `--export-csv chat.csv` |
| `--export-md` | 导出 Markdown 文件 | `--export-md report.md` |

### 分析参数

| 参数 | 说明 | 示例 |
|------|------|------|
| `--keywords` | 自定义关键词（逗号分隔） | `--keywords "芯片,人工智能"` |

### 其他参数

| 参数 | 说明 |
|------|------|
| `--refresh` | ⚠️ 高风险：强制刷新微信数据（会 attach 进程，可能触发风控） |

---

## 🎯 常见使用场景

### 场景 1: 投资群每日复盘

```bash
python3 wechat_direct.py \
  --group "我的投资讨论群" \
  --days 1 \
  --output today_report.json \
  --export-md today_report.md \
  --keywords "芯片,半导体,宁波战法"
```

### 场景 2: 一周回顾报告

```bash
python3 wechat_direct.py \
  --group "我的投资讨论群" \
  --days 7 \
  --export-md week_report.md \
  --export-csv week_chat.csv
```

### 场景 3: 完整历史存档

```bash
python3 wechat_direct.py \
  --group "我的投资讨论群" \
  --all-time \
  --output full_archive.json
```

### 场景 4: 特定关键词追踪

```bash
python3 wechat_direct.py \
  --group "我的投资讨论群" \
  --days 30 \
  --keywords "中国卫星,张江高科,凯中精密" \
  --export-md stocks_mention.md
```

---

## 🎙️ 语音消息处理

### 查看群内语音

```bash
vchat voice-ls "投资讨论群"
```

### 转写单条语音

```bash
vchat voice-transcribe "投资讨论群" --local-id 11239
```

### 从 wechat_direct 读到的语音标记

聊天记录中的语音消息会被标记为 `type: "voice"`，内容通常是 `[语音]` 或 `[voice]`。

```bash
# 在 CSV 或 JSON 中查找语音
grep "voice" chat.csv
jq '.raw_messages[] | select(.type=="voice")' report.json
```

---

## 🔧 故障排除

### 问题 1: vchat 命令未找到

**症状**：`vchat CLI 未安装`

**解决**：
```bash
# 检查是否安装
which vchat

# 如果没有，按前置要求安装
pip3 install -e ~/.vchat-repo
```

### 问题 2: WeChat 主进程没在跑

**症状**：`WeChat 主进程没在跑`

**解决**：
- 打开微信应用（必须保持运行）
- 脚本默认不执行 refresh，直接读取已解密数据

### 问题 3: 读取不到最新消息

**症状**：读到的最后消息是几分钟前的

**原因**：vchat 的缓存有延迟

**解决**：
```bash
# 手动解密最新数据（建议频率：每月 ≤ 1 次）
sudo vchat decrypt

# 之后使用 --use-db 直接读取已解密数据（安全模式）
python3 wechat_direct.py --group "群名" --use-db ...
```

> ⚠️ **安全提示**：`sudo vchat decrypt` 会 attach 微信进程，可能触发风控。避免频繁执行。

### 问题 4: 权限错误

**症状**：`PermissionError` 或 `Permission denied`

**原因**：数据目录权限问题

**解决**：
```bash
# 修复权限
sudo chown -R $(whoami):staff ~/.vchat/data
```

### 问题 5: 群名找不到

**症状**：`没有读取到任何消息`

**原因**：群名不匹配或群不存在

**解决**：
```bash
# 列出所有群
vchat groups list

# 或用精确的群名
python3 wechat_direct.py --group "投资讨论群" --days 1
```

---

## 📊 输出数据结构

### JSON 完整结构

```json
{
  "stats": {
    "total_messages": 256,
    "text_messages": 240,
    "voice_messages": 16,
    "lead_speaker_name": "张三",
    "lead_speaker_messages": 78,
    "lead_speaker_percentage": 30,
    "active_days": 1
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
      "text": "今天芯片板块表现很强",
      "who": "张三",
      "date": "2026-05-20",
      "tag": "观点分享"
    }
  ],
  "daily_activity": [
    {
      "date": "2026-05-20",
      "count": 256
    }
  ],
  "raw_messages": [
    {
      "time": "2026-05-20 10:30:45",
      "sender": "张三",
      "content": "今天芯片板块很强",
      "type": "text"
    },
    {
      "time": "2026-05-20 10:31:12",
      "sender": "李四",
      "content": "[语音]",
      "type": "voice"
    }
  ]
}
```

### CSV 列说明

| 列名 | 说明 | 示例 |
|------|------|------|
| time | 消息时间 | 2026-05-20 10:30:45 |
| sender | 发言人名称 | 张三 |
| content | 消息内容 | 今天芯片板块很强 |
| type | 消息类型 | text 或 voice |

---

## 🔄 自动化流程示例

### 每日自动导出报告

```bash
#!/bin/bash
# daily_export.sh

GROUP="投资讨论群"
DATE=$(date +%Y%m%d)
OUTPUT_DIR="$HOME/GroupReports"

mkdir -p "$OUTPUT_DIR"

python3 wechat_direct.py \
  --group "$GROUP" \
  --days 1 \
  --output "$OUTPUT_DIR/report_$DATE.json" \
  --export-csv "$OUTPUT_DIR/chat_$DATE.csv" \
  --export-md "$OUTPUT_DIR/report_$DATE.md"

echo "✓ 报告已生成到 $OUTPUT_DIR"
```

### 定时任务

```bash
# 每天 18:00 自动运行
0 18 * * * /bin/bash ~/daily_export.sh >> ~/daily_export.log 2>&1
```

---

## 📚 与其他工具的对比

| 功能 | wechat_direct.py | wechat_parser.py | group-daily skill |
|------|------------------|------------------|-------------------|
| 需要准备文件 | ❌ | ✅ | ❌ |
| 实时读取 | ✅ | ❌ | ✅ |
| 语音转写 | ✅（via vchat） | ✅（via Whisper） | ✅（via vchat） |
| JSON 输出 | ✅ | ✅ | ❌ |
| CSV/MD 导出 | ✅ | ✅ | ❌ |
| 完整记录导出 | ✅ | ✅ | ❌ |
| 生成杂志风报告 | ❌ | ❌ | ✅ |

---

## 🎯 推荐使用流程

```
1. 日常快速查看统计
   → python3 wechat_direct.py --group "群名" --days 1

2. 定期生成报告
   → python3 wechat_direct.py --group "群名" --days 1 \
     --output report.json --export-md report.md

3. 长期存档
   → python3 wechat_direct.py --group "群名" --all-time \
     --output full_archive.json

4. 特殊分析
   → python3 wechat_direct.py --group "群名" --days 30 \
     --keywords "特定话题" --export-csv topic_tracking.csv
```

---

## 🤝 与 group-daily skill 的区别

- **wechat_direct.py** — 数据提取 + 分析工具（快速、灵活、自动化友好）
- **group-daily skill** — 一体化日报生成（美观、可分享、故事化）

可以结合使用：
1. 用 wechat_direct 快速拉取和分析数据
2. 用 group-daily 生成精美杂志风报告

