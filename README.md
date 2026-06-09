# VChat - 微信群聊天记录读取与分析工具

> 直接读取微信数据库，无需手动导出文件。支持按时间段分段拉取、统计分析、多格式导出、语音转写。

---

## ✨ 核心特性

- 🔒 **零文件准备** — 通过 vchat CLI 直接读取微信数据库
- 📅 **分段拉取** — 支持自定义日期范围，大群消息一段一段拉
- 📊 **统计分析** — 发言排行、热词热股、每日活跃度、金句摘抄
- 📤 **多格式导出** — JSON（结构化）/ CSV（Excel）/ Markdown（可读）
- 🎙️ **语音转写** — 自动识别语音消息，`--transcribe` 一键转写为文字
- 🔍 **关键词追踪** — 自定义关键词过滤

---

## 🚀 安装与配置

### 系统要求

| 依赖 | 版本要求 | 用途 | 必需？ |
|------|----------|------|--------|
| **Python 3** | ≥ 3.7 | 运行脚本 | ✅ 必需 |
| **vchat CLI** | 最新版 | 读取微信数据库 | ✅ 必需 |
| **WeChat（微信）** | Mac/Windows 最新版 | 提供数据源 | ✅ 必需 |
| **ffmpeg** | 任意版本 | Whisper 语音转写依赖 | ⚡ 语音转写必需 |
| **openai-whisper** | 最新版 | 语音转文字模型 | ⚡ 语音转写必需 |
| **numba** | ≥ 0.60 | Whisper 运行依赖 | ⚡ 语音转写必需 |

> ⚡ 标记 = 不用语音转写功能时可跳过

### 1. 安装 vchat CLI（必需）

```bash
git clone https://github.com/zhuxingsheng/vchat ~/.vchat-repo
cd ~/.vchat-repo
pip3 install -e .
```

验证：

```bash
vchat --version
```

### 2. 安装 ffmpeg（语音转写必需）

ffmpeg 是 Whisper 转写语音的前置依赖。

**macOS（Homebrew）：**

```bash
brew install ffmpeg
```

**Ubuntu/Debian：**

```bash
sudo apt install ffmpeg
```

**Windows：**
- 下载 https://ffmpeg.org/download.html 并解压到 PATH 目录
- 或 `choco install ffmpeg`

验证：

```bash
ffmpeg -version
```

### 3. 安装 openai-whisper + numba（语音转写必需）

```bash
pip3 install openai-whisper numba --break-system-packages
```

> ⚠️ 如果 numba 安装失败（编译错误），尝试指定兼容版本：
> ```bash
> pip3 install llvmlite==0.43.0 numba==0.60.0 --break-system-packages
> ```

验证：

```bash
python3 -c "import whisper; print('whisper OK')"
python3 -c "import numba; print('numba OK')"
```

### 4. 安全使用说明（重要）

⚠️ **微信风控风险提示**

微信 4.x 版本的风控算法会检测进程 attach 行为（如 `task_for_pid`、`ptrace`），可能导致账号被限制登录。

**安全策略：**
- ✅ **默认安全模式**：脚本默认不执行任何 attach 进程的操作
- ⚠️ **手动解密**：仅在必要时手动运行 `sudo vchat decrypt`（建议频率：每月 ≤ 1 次）
- ✅ **日常使用**：使用 `--use-db` 直接读取已解密的 SQLite 数据库

**参考风险案例：** https://github.com/jackwener/wx-cli/issues/75

> 💡 **最佳实践**：
> 1. 首次使用时运行一次 `sudo vchat decrypt`
> 2. 之后所有查询都用 `--use-db` 参数
> 3. 避免频繁解密，减少风控风险

### 5. 首次解密微信数据库

```bash
sudo vchat decrypt
```

> ⚠️ 需要 sudo 权限。首次运行后 vchat 会缓存解密密钥，后续大部分情况不需要重复解密。
> 但如果发现数据不完整（尤其是最近的语音消息缺失），需要重新跑 `sudo vchat decrypt`。

### 6. 确保微信在运行

```bash
ps aux | grep WeChat   # macOS
Get-Process | findstr WeChat  # Windows
```

### 7. 验证环境（一键检查）

```bash
vchat doctor           # 检查 vchat 数据库状态
vchat --version        # 检查 vchat 版本
python3 --version      # 检查 Python
ffmpeg -version        # 检查 ffmpeg（语音转写需要）
python3 -c "import whisper"  # 检查 Whisper（语音转写需要）
```

全部通过即可开始使用。

---

## 📖 使用方式

### 基础命令

```bash
python3 wechat_direct.py --group "群名" --days 1
```

### 按时间段分段拉取（⭐ 大群推荐）

大群消息量太大，一次性拉全部容易超时或数据丢失。**分段拉取**是推荐做法：

```bash
# 拉指定日期范围的记录
python3 wechat_direct.py --group "大群名" --start-date 2026-01-01 --end-date 2026-01-31

# 拉某一周
python3 wechat_direct.py --group "大群名" --start-date 2026-05-01 --end-date 2026-05-07

# 拉某一天
python3 wechat_direct.py --group "大群名" --start-date 2026-05-20 --end-date 2026-05-20
```

> **参数说明：**
> - `--start-date` — 起始日期，格式 `YYYY-MM-DD`
> - `--end-date` — 结束日期，格式 `YYYY-MM-DD`（含当天）
> - 两个参数同时指定时，`--days` 参数无效
> - 消息时间在 `[start-date 00:00:00, end-date 23:59:59]` 范围内的才会保留

### 分段拉取 + 导出（完整工作流）

```bash
# 第 1 段：1月
python3 wechat_direct.py --group "大群名" \
  --start-date 2026-01-01 --end-date 2026-01-31 \
  --output seg_01.json --export-csv seg_01.csv --export-md seg_01.md

# 第 2 段：2月
python3 wechat_direct.py --group "大群名" \
  --start-date 2026-02-01 --end-date 2026-02-28 \
  --output seg_02.json --export-csv seg_02.csv --export-md seg_02.md

# 第 3 段：3月
python3 wechat_direct.py --group "大群名" \
  --start-date 2026-03-01 --end-date 2026-03-31 \
  --output seg_03.json --export-csv seg_03.csv --export-md seg_03.md

# ... 按月继续拉
```

### 其他时间模式

```bash
# 近 N 天（默认 --days 1）
python3 wechat_direct.py --group "群名" --days 7

# 全部历史（小群可用，大群慎用）
python3 wechat_direct.py --group "群名" --all-time --count 20000
```

| 模式 | 参数 | 适用场景 |
|------|------|----------|
| **分段拉取** | `--start-date` + `--end-date` | ⭐ 大群，按月/周/天一段一段拉 |
| **近 N 天** | `--days N` | 日常快速查看，小群 |
| **全部历史** | `--all-time` | 小群完整存档 |

---

## 🎙️ 语音转写

聊天记录中的语音消息默认标记为 `type: "voice"`，内容显示 `[语音]`。

加 `--transcribe` 参数即可自动将语音转写为文字：

```bash
# 近 7 天 + 语音转写
python3 wechat_direct.py --group "投资群" --days 7 --transcribe --format all

# 按日期范围 + 语音转写
python3 wechat_direct.py --group "投资群" \
  --start-date 2026-05-01 --end-date 2026-05-31 \
  --transcribe --export-md month_report.md
```

> **转写原理：**
> 1. 通过 `vchat voice-ls` 获取语音 local_id 和时间戳索引
> 2. 用时间戳匹配消息中的语音消息
> 3. 逐条调用 `vchat voice-transcribe`（内部使用 Whisper 模型）转写
> 4. 转写成功后 `[语音]` 替换为文字内容，类型变为 `text`
> 5. 转写失败的保留原 `[语音]` 标记
>
> ⚠️ **前置依赖：** ffmpeg + openai-whisper + numba（见安装章节）
> ⚠️ **数据刷新：** 如果部分语音转写失败，可能是本地缓存不完整，需跑 `sudo vchat decrypt` 刷新

### 转写失败自动重试

每条语音转写失败后会自动重试，默认重试 **2 次**，可通过 `--transcribe-retries` 调整：

```bash
# 默认重试 2 次
python3 wechat_direct.py --group "投资群" --days 7 --transcribe

# 重试 3 次（更顽固的失败条目）
python3 wechat_direct.py --group "投资群" --days 7 --transcribe --transcribe-retries 3
```

### 转写日志

`--transcribe` 会自动记录一份转写日志 JSON，包含每条失败语音的详细信息（时间、发言人、local_id、失败原因）。

```bash
# 不指定日志文件 → 自动生成带日期的日志
#   如 transcribe_log-20260601-20260607.json
python3 wechat_direct.py --group "投资群" --days 7 --transcribe --format all

# 手动指定日志路径
python3 wechat_direct.py --group "投资群" --days 7 --transcribe \
  --transcribe-log my_log.json --output my_report.json
```

日志内容示例：

```json
{
  "group": "投资群",
  "total_voice": 20,
  "success": 15,
  "failed": 5,
  "failed_items": [
    {
      "time": "2026-06-01 19:04:00",
      "sender": "张三",
      "reason": "local_id_not_found",
      "content": "[语音][语音]"
    },
    {
      "time": "2026-06-02 10:15:00",
      "sender": "李四",
      "local_id": "12563",
      "reason": "transcribe_failed",
      "content": "[语音][语音]"
    }
  ]
}
```

> **失败原因说明：**
> - `local_id_not_found` — voice-ls 索引中没有对应时间戳的语音（数据未刷新到本地）
> - `transcribe_failed` — Whisper 转写失败（重试后仍然失败）

### 重跑失败条目（retry_transcribe.py）

先刷新微信数据，再用日志重跑失败的语音：

```bash
# Step 1: 刷新数据
sudo vchat decrypt

# Step 2: 查看日志（哪些失败了、为什么）
python3 retry_transcribe.py --log transcribe_log-20260601-20260607.json --show

# Step 3: 重跑失败条目（更新 JSON 和 Markdown）
python3 retry_transcribe.py --log transcribe_log-20260601-20260607.json \
  --json report-20260601-20260607.json --update-md report-20260601-20260607.md

# 重跑时也可以增加重试次数
python3 retry_transcribe.py --log transcribe_log-20260601-20260607.json \
  --json report-20260601-20260607.json --retries 3
```

> `retry_transcribe.py` 会更新原 JSON 中的语音内容（转写成功的从 `[语音]` 变为文字），
> 同时更新日志文件（移除已成功的条目）。如果还有剩余失败条目，可以继续重跑。

### 手动转写单条语音

```bash
# 查看群内语音列表
vchat voice-ls "群名"

# 转写单条语音（通过 local_id）
vchat voice-transcribe "群名" --local-id 12563
```

---

## 📤 导出格式

### 自动文件名（带日期范围）

不手动指定文件名时，输出文件自动带上消息的起止日期，格式为 `report-yyyyMMdd-yyyyMMdd.*`：

```bash
# 不指定文件名 → 自动生成
python3 wechat_direct.py --group "白鹿泉边" --start-date 2026-06-01 --end-date 2026-06-02 --format all

# 自动生成：
#   report-20260601-20260602.json
#   report-20260601-20260602.csv
#   report-20260601-20260602.md
```

语音转写日志也自动带日期：

```bash
# --transcribe 不指定 --transcribe-log 时
#   → 自动生成 transcribe_log-20260601-20260602.json
```

手动指定文件名时，则使用指定的名称：

```bash
python3 wechat_direct.py --group "白鹿泉边" --days 1 \
  --output my_report.json --export-md my_report.md --export-csv my_report.csv
```

### 一条命令出所有格式

```bash
python3 wechat_direct.py --group "群名" --days 1 --format all
```

### 指定格式

```bash
# 仅 JSON（完整结构化数据）
python3 wechat_direct.py --group "群名" --days 1 --format json --output report.json

# 仅 CSV（Excel 兼容）
python3 wechat_direct.py --group "群名" --days 1 --format csv --export-csv chat.csv

# 仅 Markdown（可读报告）
python3 wechat_direct.py --group "群名" --days 1 --format md --export-md report.md
```

### 从已有 JSON 转换

```bash
python3 export_csv.py report.json chat.csv
python3 export_markdown.py report.json report.md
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
    "lead_speaker_percentage": 30,
    "active_days": 1
  },
  "leaderboard": [
    {"rank": 1, "name": "张三", "count": 78, "percentage": 30}
  ],
  "heatmap": [
    {"name": "芯片", "count": 45, "category": "热门话题", "color": "accent"}
  ],
  "quotes": [
    {"text": "今天芯片板块表现很强势", "who": "张三", "date": "2026-05-20", "tag": "观点分享"}
  ],
  "daily_activity": [
    {"date": "2026-05-20", "count": 256}
  ],
  "raw_messages": [
    {"time": "2026-05-20 10:30:45", "sender": "张三", "content": "今天芯片板块很强", "type": "text"}
  ]
}
```

### CSV 列

| 列 | 说明 | 示例 |
|----|------|------|
| time | 消息时间 | 2026-05-20 10:30:45 |
| sender | 发言人 | 张三 |
| content | 消息内容 | 今天芯片板块很强 |
| type | 消息类型 | text / voice / media |

> **type 字段说明：**
> - `text` — 文字消息（包括转写后的语音）
> - `voice` — 未转写的语音消息，内容为 `[语音]`
> - `media` — 图片/视频/系统消息

---

## 🛠️ 完整参数说明

### 必需参数

| 参数 | 说明 |
|------|------|
| `--group` | 微信群名称（精确匹配） |

### 时间范围参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--days N` | 获取近 N 天记录 | `1` |
| `--start-date YYYY-MM-DD` | 起始日期（分段拉取） | — |
| `--end-date YYYY-MM-DD` | 结束日期（分段拉取，含当天） | — |
| `--all-time` | 获取全部历史记录 | — |
| `--count N` | 最多读取条数 | `5000` |

> **优先级**：`--start-date` + `--end-date` > `--days` > `--all-time`

### 输出参数

| 参数 | 说明 |
|------|------|
| `--output` | JSON 文件路径 |
| `--export-csv` | CSV 文件路径 |
| `--export-md` | Markdown 文件路径 |
| `--format` | 输出格式：`md`（默认）/ `json` / `csv` / `all` |

### 分析参数

| 参数 | 说明 |
|------|------|
| `--keywords` | 自定义关键词，逗号分隔 |

### 语音转写参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--transcribe` | 转写语音消息为文字（需 ffmpeg + whisper） | 不转写 |
| `--transcribe-retries N` | 每条语音失败后重试次数 | `2` |
| `--transcribe-log FILE` | 转写日志文件路径（记录失败条目） | 自动生成 |

### 其他参数

| 参数 | 说明 |
|------|------|
| `--refresh` | ⚠️ 高风险：强制刷新微信数据（会 attach 进程，可能触发风控） |

---

## 🎯 常见场景

### 场景 1：大群按月分段存档

```bash
# 批量脚本示例
for MONTH in 01 02 03 04 05; do
  python3 wechat_direct.py --group "大群名" \
    --start-date 2026-${MONTH}-01 --end-date 2026-${MONTH}-31 \
    --output seg_${MONTH}.json --format json
done
```

### 场景 2：投资群每日复盘（含语音转写）

```bash
python3 wechat_direct.py --group "投资群" --days 1 \
  --transcribe --output today.json --export-md today.md \
  --keywords "芯片,半导体,宁波战法"
```

### 场景 3：一周回顾

```bash
python3 wechat_direct.py --group "投资群" \
  --start-date 2026-05-15 --end-date 2026-05-21 \
  --export-md week_report.md --export-csv week_chat.csv
```

### 场景 4：关键词追踪（长周期）

```bash
python3 wechat_direct.py --group "投资群" \
  --start-date 2026-01-01 --end-date 2026-05-31 \
  --keywords "中国卫星,张江高科,凯中精密" \
  --export-csv stocks_tracking.csv
```

---

## 🔧 工具一览

| 文件 | 说明 | 使用场景 |
|------|------|----------|
| `wechat_direct.py` | **主工具**：直接读取微信数据 + 分析 + 导出 + 语音转写 | vchat 可用时首选 |
| `retry_transcribe.py` | 从转写日志重跑失败语音条目 | 语音转写部分失败后重试 |
| `wechat_parser.py` | 解析已导出的 `.txt` 聊天记录文件 | vchat 不可用时的备选 |
| `export_csv.py` | JSON → CSV 转换 | 从已有 JSON 生成 Excel 兼容文件 |
| `export_markdown.py` | JSON → Markdown 转换 | 从已有 JSON 生成可读报告 |

---

## ❓ 常见问题

### Q: 大群消息太多，一次拉不完怎么办？

**A:** 用 `--start-date` 和 `--end-date` 分段拉取：

```bash
# 按月一段一段拉
python3 wechat_direct.py --group "大群" --start-date 2026-01-01 --end-date 2026-01-31 --output seg_01.json
python3 wechat_direct.py --group "大群" --start-date 2026-02-01 --end-date 2026-02-28 --output seg_02.json
```

每段独立存储为 JSON，后续可用 `jq` 或脚本合并。

### Q: 读不到最新消息？

**A:** 需要手动解密微信数据：

```bash
sudo vchat decrypt       # 解密最新数据（首次或数据不完整时）
```

> ⚠️ **安全提示**：`sudo vchat decrypt` 会 attach 微信进程读取内存，可能触发风控。建议：
> - 仅在必要时运行（如首次使用、数据大更新）
> - 运行频率：每月 ≤ 1 次
> - 日常查询用 `--use-db` 直接读取已解密数据

### Q: 语音转写失败？

**A:** 检查以下几点：

1. **ffmpeg 是否安装**：`ffmpeg -version`
2. **whisper 是否安装**：`python3 -c "import whisper"`
3. **微信数据是否完整**：语音不在本地缓存时会转写失败，跑 `sudo vchat decrypt` 刷新

### Q: 群名找不到？

**A:** 搜索确认群名：

```bash
vchat search "群名关键词"
vchat stats-top-groups   # 按消息量列出所有群
```

### Q: `--start-date` 和 `--days` 同时指定会怎样？

**A:** `--start-date` + `--end-date` 优先。指定了日期范围后 `--days` 会被忽略。

### Q: 如何合并多段 JSON？

**A:**

```bash
# 用 jq 合并 raw_messages
jq -s '[.[].raw_messages] | add' seg_01.json seg_02.json seg_03.json > merged_messages.json

# 或用 Python 脚本合并（保留完整 stats）
python3 -c "
import json, sys
all_msgs = []
for f in sys.argv[1:]:
    d = json.load(open(f))
    all_msgs.extend(d['raw_messages'])
json.dump({'raw_messages': all_msgs, 'total': len(all_msgs)}, open('merged.json','w'), ensure_ascii=False, indent=2)
" seg_01.json seg_02.json seg_03.json
```

---

## 📁 项目结构

```
vchat/
├── wechat_direct.py       # 主工具：直接读取 + 分析 + 导出 + 语音转写
├── retry_transcribe.py    # 从转写日志重跑失败语音条目
├── wechat_parser.py       # 备选：解析 .txt 聊天记录文件
├── export_csv.py          # JSON → CSV
├── export_markdown.py     # JSON → Markdown
├── README.md              # ← 本文件
├── README_wechat_direct.md  # wechat_direct 详细文档
├── README_wechat_parser.md  # wechat_parser 详细文档
├── EXPORT_ALL_GUIDE.md    # 全量导出指南
├── WINDOWS_SETUP.md       # Windows 安装指南
├── quick_start_windows.py # Windows 交互式启动脚本
└── quick_start.bat        # Windows 批处理启动
```

---

## 📚 相关文档

- [wechat_direct 详细文档](README_wechat_direct.md) — 参数、输出结构、语音处理
- [wechat_parser 详细文档](README_wechat_parser.md) — 文本文件解析、Whisper 语音转写
- [全量导出指南](EXPORT_ALL_GUIDE.md) — `--all-time` 用法和性能建议
- [Windows 安装指南](WINDOWS_SETUP.md) — Windows 环境完整安装流程

---

## 🤝 与 group-daily skill 的关系

| 功能 | wechat_direct.py | group-daily skill |
|------|------------------|-------------------|
| 数据提取 | ✅ | ✅ |
| 统计分析 | ✅ | ❌（由 wechat_direct 完成） |
| 多格式导出 | ✅ JSON/CSV/MD | ❌ |
| 语音转写 | ✅ --transcribe | ✅ MCP |
| 杂志风日报 | ❌ | ✅ HTML+PNG 长图 |

推荐组合：先用 `wechat_direct --transcribe` 拉取、转写和分析数据，再用 `group-daily` 生成精美日报。

---

## 📝 许可证

基于 group-daily skill 提取和扩展，遵循原项目许可证。