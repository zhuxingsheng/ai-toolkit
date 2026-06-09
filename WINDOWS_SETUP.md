# Windows 环境安装指南 - 微信聊天记录解析工具

## 📋 前置条件

- Windows 10 / 11（建议最新版本）
- 已安装微信（最新版本）
- 网络连接（用于下载依赖）

---

## 第 1 步：安装 Python

### 方法 A：官方安装程序（推荐新手）

1. **下载 Python**
   - 访问 https://www.python.org/downloads/
   - 点击 "Download Python 3.11" （或更新版本）
   - 下载 Windows installer（64-bit）

2. **运行安装程序**
   - 双击 `python-3.11.x-amd64.exe`
   - ⚠️ **重要**：勾选 **"Add Python to PATH"**

   ![Python 安装截图说明]
   ```
   ☑ Install launcher for all users
   ☑ Add Python 3.11 to PATH  ← 必须勾选
   
   [Install Now]
   ```

3. **验证安装**
   - 打开 PowerShell（Win 键 + X，选择 "Windows PowerShell"）
   - 输入：`python --version`
   - 应该看到：`Python 3.11.x` （x 是具体版本号）

### 方法 B：通过 Chocolatey（高级用户）

```powershell
# 安装 Chocolatey（如果还没装）
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
iex ((New-Object System.Net.ServicePointManager).SecurityProtocol = 'Tls12'; (New-Object System.Net.WebClient).DownloadString('https://community.chocolatey.org/install.ps1'))

# 安装 Python
choco install python --version=3.11.0
```

### 方法 C：通过 Windows Store

- 打开 Microsoft Store
- 搜索 "Python 3.11"
- 点击 "Get" 安装

---

## 第 2 步：下载工具代码

### 方式 1：直接下载（推荐简单）

1. **创建工作目录**
   ```powershell
   # 打开 PowerShell
   mkdir C:\wechat-tools
   cd C:\wechat-tools
   ```

2. **下载文件**
   - 下载以下文件到 `C:\wechat-tools\`：
     - `wechat_direct.py`
     - `wechat_parser.py`
     - `export_csv.py`
     - `export_markdown.py`

   或者用 Git：
   ```powershell
   cd C:\wechat-tools
   git clone https://github.com/zhuxingsheng/ai-toolkit.git
   cd ai-toolkit\vchat
   ```

### 方式 2：通过 Git 克隆

如果还没装 Git：
- 访问 https://git-scm.com/download/win
- 下载并安装（默认选项即可）

然后：
```powershell
git clone https://github.com/zhuxingsheng/ai-toolkit.git C:\wechat-tools
cd C:\wechat-tools\vchat
```

---

## 第 3 步：安装 vchat CLI（必需！）

这是从微信读取数据的关键工具。

### 3.1 克隆 vchat 仓库

```powershell
cd C:\
git clone https://github.com/zhuxingsheng/vchat.git
cd vchat
```

### 3.2 安装 vchat 依赖

```powershell
# 安装 vchat（开发模式）
pip install -e .
```

输出应该看起来像：
```
Successfully installed vchat-0.1.0
```

### 3.3 验证 vchat 安装

```powershell
vchat --version
```

应该看到类似：
```
vchat version 0.1.0
```

如果报错 `vchat: 找不到命令`，尝试：
```powershell
python -m vchat --version
```

---

## 第 4 步：安装 Python 依赖

### 4.1 进入工具目录

```powershell
cd C:\wechat-tools\vchat
```

### 4.2 安装依赖

```powershell
# 安装必需的 Python 包
pip install openai-whisper
pip install requests
```

验证：
```powershell
python -c "import whisper; print(whisper.__version__)"
```

---

## 第 5 步：验证 Windows 特定配置

### 5.1 微信必须正在运行

vchat 需要微信进程激活才能读取数据。

```powershell
# 检查微信是否运行
Get-Process | findstr WeChat
```

如果看到 `WeChat.exe` 说明正常。如果看不到，请先打开微信。

### 5.2 Windows 权限配置

⚠️ **Windows 上没有 `sudo`**，所以不需要配置 NOPASSWD。

但某些操作可能需要管理员权限。如果遇到权限问题，可以：

```powershell
# 以管理员身份运行 PowerShell

# 然后重新运行脚本
python wechat_direct.py --group "群名" --days 1
```

---

## 第 6 步：运行脚本

### 6.1 快速测试

```powershell
cd C:\wechat-tools\vchat

# 列出所有微信群
python -m vchat groups list
```

### 6.2 运行第一个报告

```powershell
# 读取最近 1 天的聊天记录
python wechat_direct.py --group "投资讨论群" --days 1
```

预期输出：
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

### 6.3 完整导出（生成所有格式）

```powershell
python wechat_direct.py `
  --group "投资讨论群" `
  --days 1 `
  --output report.json `
  --export-csv chat.csv `
  --export-md report.md `
  --keywords "芯片,人工智能"
```

生成的文件会在当前目录：
- `report.json` — 完整数据
- `chat.csv` — Excel 兼容格式
- `report.md` — Markdown 报告

---

## 🎯 常见 Windows 问题排查

### 问题 1：Python 不在 PATH 中

**症状**：
```
'python' 不是内部或外部命令
```

**解决**：
```powershell
# 方式 A：使用绝对路径
C:\Users\YourName\AppData\Local\Programs\Python\Python311\python.exe wechat_direct.py --group "群名" --days 1

# 方式 B：重新安装 Python 并勾选 "Add to PATH"

# 方式 C：手动添加到 PATH
$env:Path += ";C:\Users\YourName\AppData\Local\Programs\Python\Python311"
python --version
```

### 问题 2：vchat 命令找不到

**症状**：
```
vchat: 找不到命令
```

**解决**：
```powershell
# 检查 pip 安装位置
pip show vchat

# 用 Python 模块方式运行
python -m vchat --version

# 或检查 vchat 是否在 PATH
where vchat

# 如果不在，手动添加到 PATH
$env:Path += ";C:\Users\YourName\AppData\Local\Programs\Python\Python311\Scripts"
vchat --version
```

### 问题 3：找不到群名

**症状**：
```
没有读取到任何消息
```

**解决**：
```powershell
# 先列出所有群（确保群名正确）
python -m vchat groups list

# 然后用精确的群名
python wechat_direct.py --group "我的投资讨论群" --days 1
```

### 问题 4：权限不足 / 拒绝访问

**症状**：
```
PermissionError: [Errno 13] Permission denied
```

**解决**：
```powershell
# 以管理员身份打开 PowerShell（右键选择"以管理员身份运行"）
# 然后重新运行脚本

python wechat_direct.py --group "投资讨论群" --days 1
```

### 问题 5：微信找不到

**症状**：
```
WeChat 主进程没在跑
```

**解决**：
1. 打开微信应用
2. 保持微信在后台运行
3. 重新运行脚本

---

## 📦 快速参考命令

### 基础用法

```powershell
# 查看帮助
python wechat_direct.py --help

# 查看统计（只输出到屏幕）
python wechat_direct.py --group "群名" --days 1

# 生成 JSON 报告
python wechat_direct.py --group "群名" --days 1 --output report.json

# 导出为 CSV（Excel 兼容）
python wechat_direct.py --group "群名" --days 1 --export-csv chat.csv

# 导出为 Markdown
python wechat_direct.py --group "群名" --days 1 --export-md report.md
```

### 高级用法

```powershell
# 获取最近 7 天，指定关键词，同时导出三种格式
python wechat_direct.py `
  --group "群名" `
  --days 7 `
  --keywords "芯片,人工智能,ETF" `
  --output weekly_report.json `
  --export-csv weekly_chat.csv `
  --export-md weekly_report.md

# 获取全部历史记录
python wechat_direct.py --group "群名" --all-time --output full_archive.json

# 直接读取已解密数据库（安全模式，推荐日常使用）
python wechat_direct.py --group "群名" --days 1 --use-db
```

---

## 📝 使用解析过的文件（不需要 vchat）

如果你已经有导出的聊天记录文件（`.txt`），可以用 `wechat_parser.py` 而不需要 vchat：

```powershell
# 分析 chat.txt 文件
python wechat_parser.py --chat-log chat.txt --output report.json

# 导出为 CSV
python export_csv.py report.json chat.csv

# 导出为 Markdown
python export_markdown.py report.json report.md
```

---

## 🔄 自动化脚本（Windows 批处理）

创建 `daily_report.bat` 文件：

```batch
@echo off
setlocal enabledelayedexpansion

REM 设置变量
set GROUP=投资讨论群
set DATE=%date:~10,4%%date:~4,2%%date:~7,2%
set OUTPUT_DIR=%USERPROFILE%\Desktop\GroupReports
set SCRIPT_DIR=C:\wechat-tools\vchat

REM 创建输出目录
if not exist "%OUTPUT_DIR%" mkdir "%OUTPUT_DIR%"

REM 运行脚本
cd /d "%SCRIPT_DIR%"
python wechat_direct.py ^
  --group "%GROUP%" ^
  --days 1 ^
  --output "%OUTPUT_DIR%\report_%DATE%.json" ^
  --export-csv "%OUTPUT_DIR%\chat_%DATE%.csv" ^
  --export-md "%OUTPUT_DIR%\report_%DATE%.md"

echo.
echo ✓ 报告已生成到 %OUTPUT_DIR%
pause
```

双击运行即可。

---

## 📅 定时运行（Windows 任务计划）

在 Windows 中设置自动每日运行：

1. **打开任务计划程序**
   - Win 键 + R
   - 输入：`taskschd.msc`
   - 点击确定

2. **创建基本任务**
   - 右键 "任务计划程序库" → "创建基本任务"
   - 名称：`每日微信群报告`
   - 触发器：每天（例如 18:00）
   - 操作：启动程序
     - 程序：`C:\wechat-tools\vchat\daily_report.bat`
   - 完成

3. **设置运行权限**
   - 右键新创建的任务 → 属性
   - "常规" 标签：勾选 "以最高权限运行"
   - 确定

---

## 💾 文件位置参考

Windows 典型安装路径：

```
C:\
├── Python311/                  # Python 安装目录
│   ├── python.exe
│   └── Scripts/                # pip 安装的脚本
│       └── vchat.exe
│
├── vchat/                       # vchat 源代码
│   ├── setup.py
│   └── vchat/
│
└── wechat-tools/                # 你的工作目录
    └── vchat/
        ├── wechat_direct.py
        ├── wechat_parser.py
        ├── export_csv.py
        ├── export_markdown.py
        ├── report.json          # 生成的输出
        ├── chat.csv
        └── report.md
```

---

## ✅ 完整检查清单

安装完成后，逐项检查：

- [ ] Python 已安装（`python --version`）
- [ ] vchat 已安装（`vchat --version`）
- [ ] Whisper 已安装（`pip show openai-whisper`）
- [ ] 微信在运行（Win 键，搜索 WeChat）
- [ ] 能列出群列表（`python -m vchat groups list`）
- [ ] 能读取聊天记录（`python wechat_direct.py --group "群名" --days 1`）

全部通过 ✓ 就可以开始使用了！

---

## 🆘 获取帮助

如果遇到问题：

1. **检查错误信息**
   ```powershell
   # 运行时看详细错误
   python wechat_direct.py --group "群名" --days 1 2>&1 | Tee-Object -Variable output
   $output
   ```

2. **查看日志**
   ```powershell
   # 保存输出到文件
   python wechat_direct.py --group "群名" --days 1 > log.txt 2>&1
   cat log.txt
   ```

3. **检查依赖**
   ```powershell
   pip list
   python -c "import vchat; print(vchat.__file__)"
   ```

4. **重新安装**
   ```powershell
   pip uninstall vchat -y
   pip install -e C:\vchat
   ```

---

## 📚 推荐阅读

- [Python 官方文档](https://docs.python.org/3/)
- [vchat GitHub 仓库](https://github.com/zhuxingsheng/vchat)
- [Whisper 文档](https://github.com/openai/whisper)

