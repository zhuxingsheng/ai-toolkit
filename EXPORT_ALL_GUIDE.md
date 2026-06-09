# 导出所有聊天记录 - 完整指南

## 🎯 快速答案

### 导出全部历史记录（仅 Markdown）
```bash
python wechat_direct.py --group "群名" --all-time
```

### 导出全部历史记录（所有格式）
```bash
python wechat_direct.py --group "群名" --all-time --format all
```

### 导出全部历史记录（自定义格式）
```bash
python wechat_direct.py --group "群名" --all-time --format json
python wechat_direct.py --group "群名" --all-time --format csv
python wechat_direct.py --group "群名" --all-time --format md
```

---

## 📖 详细说明

### 参数解释

| 参数 | 说明 | 示例 |
|------|------|------|
| `--group` | 微信群名称 | `--group "投资讨论群"` |
| `--all-time` | **获取全部历史记录** | `--all-time` |
| `--format` | 输出格式 | `--format all` / `md` / `json` / `csv` |
| `--count` | 最多拉取条数 | `--count 10000`（默认 5000） |

### 关键点

- **`--all-time`** — 获取从建群开始的全部聊天记录
- **不指定 `--days`** — 如果指定了 `--days`，会覆盖 `--all-time`
- **`--count` 限制** — vchat 默认一次最多拉 5000 条，可增加到 10000+

---

## 💻 常见场景

### 场景 1: 完整存档（所有格式）

```bash
python wechat_direct.py \
  --group "投资讨论群" \
  --all-time \
  --format all
```

**输出：**
- `report.md` — Markdown 报告
- `report.json` — 完整 JSON 数据
- `report.csv` — Excel 兼容 CSV

### 场景 2: 大群完整记录（增加拉取限制）

```bash
python wechat_direct.py \
  --group "投资讨论群" \
  --all-time \
  --count 20000 \
  --format all
```

**说明：**
- `--count 20000` — 拉取最多 20000 条消息
- 如果群消息超过 20000 条，会拉取最新的 20000 条

### 场景 3: 仅导出 JSON（完整结构化数据）

```bash
python wechat_direct.py \
  --group "投资讨论群" \
  --all-time \
  --format json \
  --output full_archive.json
```

**说明：**
- `--output full_archive.json` — 自定义输出文件名
- JSON 包含完整的统计数据和原始消息

### 场景 4: 仅导出 CSV（用于 Excel 分析）

```bash
python wechat_direct.py \
  --group "投资讨论群" \
  --all-time \
  --format csv \
  --export-csv full_chat.csv
```

**CSV 列：**
```
time,sender,content,type
2026-01-01 10:00:00,张三,今天芯片很强,text
2026-01-01 10:05:00,李四,[语音],voice
...
```

### 场景 5: 仅导出 Markdown（用于分享/存档）

```bash
python wechat_direct.py \
  --group "投资讨论群" \
  --all-time \
  --format md \
  --export-md full_report.md
```

### 场景 6: 自定义文件名（多格式）

```bash
python wechat_direct.py \
  --group "投资讨论群" \
  --all-time \
  --format all \
  --output archive_2026.json \
  --export-csv archive_2026.csv \
  --export-md archive_2026.md
```

---

## 🎙️ 包含语音转写

导出中还会包含语音消息的标记（`type: "voice"`）。

### 如果要转写所有语音：

```bash
# 1. 先导出全部记录
python wechat_direct.py \
  --group "投资讨论群" \
  --all-time \
  --format all

# 2. 转写所有语音（需要 vchat）
python transcribe_voices.py \
  --wav-dir ~/Projects/wechat-decrypt/decoded_voices/ \
  --filter "投资讨论群" \
  --out voices.json \
  --model base \
  --max-files 500
```

---

## 📊 导出数据结构

### JSON 格式（完整）

```json
{
  "stats": {
    "total_messages": 5000,
    "text_messages": 4800,
    "voice_messages": 200,
    "lead_speaker_name": "张三",
    "lead_speaker_percentage": 25,
    "active_days": 365
  },
  "leaderboard": [
    {"rank": 1, "name": "张三", "count": 1250, "percentage": 25},
    {"rank": 2, "name": "李四", "count": 800, "percentage": 16}
  ],
  "heatmap": [...],
  "quotes": [...],
  "daily_activity": [...],
  "raw_messages": [
    {
      "time": "2026-01-01 10:00:00",
      "sender": "张三",
      "content": "今天芯片很强",
      "type": "text"
    },
    ...
  ]
}
```

### CSV 格式（简洁）

```csv
time,sender,content,type
2026-01-01 10:00:00,张三,今天芯片很强,text
2026-01-01 10:05:00,李四,[语音],voice
```

### Markdown 格式（可读）

```markdown
# 微信聊天记录报告

📅 **时间范围**: 2026-01-01 10:00:00 ~ 2026-12-31 23:59:59

## 📊 统计信息

| 指标 | 数值 |
|------|------|
| 总消息数 | 5000 |
| 文字消息 | 4800 |
| 语音消息 | 200 |
| 活跃天数 | 365 |

## 🏆 发言排行榜

🥇 **张三** — 1250 条消息 (25%)
🥈 **李四** — 800 条消息 (16%)
...

## 💬 完整聊天记录

共 5000 条消息

### 📅 2026-01-01

💬 **张三** `2026-01-01 10:00:00`
> 今天芯片很强

🎤 **李四** `2026-01-01 10:05:00`
> [语音]

...
```

---

## ⚙️ 性能考虑

### 导出大量记录的建议

如果群有超过 5000 条消息：

```bash
# 分批导出
# 第一次：最新的 10000 条
python wechat_direct.py \
  --group "群名" \
  --all-time \
  --count 10000 \
  --export-md latest_10k.md

# 如果还有更多，需要定制脚本或分多次导出
```

### 文件大小预估

- **Markdown** — ~10MB / 5000 条消息
- **CSV** — ~5MB / 5000 条消息  
- **JSON** — ~20MB / 5000 条消息（含完整数据）

---

## 🔍 常见问题

### Q: 如何确保导出的是完整的记录？

**A:** 
```bash
# 1. 打开微信，确保激活
# 2. 强制刷新（首次导出必做）
sudo vchat decrypt  # macOS/Linux（建议频率：每月 ≤ 1 次）
# Windows 无需此步

# 3. 导出时直接读取已解密数据（安全模式）
python wechat_direct.py --group "群名" --all-time --use-db
```

> ⚠️ **安全提示**：`sudo vchat decrypt` 会 attach 微信进程，可能触发风控。日常查询用 `--use-db` 即可。
```

### Q: 为什么导出的消息数和微信显示不一样？

**A:**
- vchat 基于微信本地数据库，某些消息（撤回、删除等）可能不在数据库
- 首次导出可能需要强制刷新
- 超大群（消息数很多）可能需要增加 `--count` 参数

### Q: 导出的文件很大，怎么办？

**A:**
```bash
# 仅导出需要的格式（不要用 --format all）
python wechat_direct.py --group "群名" --all-time --format csv
# CSV 最小，约 5MB / 5000 条

# 或者分周期导出
python wechat_direct.py --group "群名" --days 30 --format csv
```

### Q: 能否导出指定时间范围的记录？

**A:**
目前支持：
```bash
# 近 N 天
python wechat_direct.py --group "群名" --days 7

# 全部
python wechat_direct.py --group "群名" --all-time

# 要导出特定日期范围，需要手工编辑脚本或用其他工具后处理 JSON
```

### Q: 导出后怎么搜索特定内容？

**A:**
```bash
# 用 Markdown 直接搜索（Ctrl+F）
cat archive.md | grep "关键词"

# 用 CSV 在 Excel 搜索
# 打开 archive.csv → Ctrl+F

# 用 JSON 用 jq 查询
cat archive.json | jq '.raw_messages[] | select(.content | contains("关键词"))'
```

---

## 🚀 一键导出脚本（Windows 批处理）

创建 `export_all.bat`：

```batch
@echo off
setlocal enabledelayedexpansion

REM 导出所有聊天记录

set GROUP=投资讨论群
set DATE=%date:~10,4%%date:~4,2%%date:~7,2%
set OUTPUT_DIR=%USERPROFILE%\Desktop\ChatArchive

mkdir "%OUTPUT_DIR%"

echo 正在导出全部聊天记录...
python wechat_direct.py ^
  --group "%GROUP%" ^
  --all-time ^
  --format all ^
  --output "%OUTPUT_DIR%\chat_%GROUP%_%DATE%.json" ^
  --export-csv "%OUTPUT_DIR%\chat_%GROUP%_%DATE%.csv" ^
  --export-md "%OUTPUT_DIR%\chat_%GROUP%_%DATE%.md"

echo.
echo ✓ 导出完成！文件保存到: %OUTPUT_DIR%
pause
```

双击运行 `export_all.bat` 即可。

---

## 📱 macOS/Linux 一键导出脚本

创建 `export_all.sh`：

```bash
#!/bin/bash

GROUP="投资讨论群"
DATE=$(date +%Y%m%d)
OUTPUT_DIR="$HOME/Documents/ChatArchive"

mkdir -p "$OUTPUT_DIR"

python3 wechat_direct.py \
  --group "$GROUP" \
  --all-time \
  --format all \
  --output "$OUTPUT_DIR/chat_${GROUP}_${DATE}.json" \
  --export-csv "$OUTPUT_DIR/chat_${GROUP}_${DATE}.csv" \
  --export-md "$OUTPUT_DIR/chat_${GROUP}_${DATE}.md"

echo "✓ 导出完成！"
ls -lh "$OUTPUT_DIR"
```

运行：
```bash
chmod +x export_all.sh
./export_all.sh
```

---

## 📝 总结

| 需求 | 命令 |
|------|------|
| **仅 Markdown（默认）** | `python wechat_direct.py --group "群名" --all-time` |
| **所有格式** | `python wechat_direct.py --group "群名" --all-time --format all` |
| **仅 JSON** | `python wechat_direct.py --group "群名" --all-time --format json` |
| **仅 CSV** | `python wechat_direct.py --group "群名" --all-time --format csv` |
| **自定义文件名** | `--output file.json --export-csv file.csv --export-md file.md` |
| **增加拉取限制** | `--count 20000` |
| **直接读取数据库（安全）** | `--use-db` |

