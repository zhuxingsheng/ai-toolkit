(*
自动播放微信群语音消息
使用方法：
1. 在微信 Mac 版打开目标群聊，翻到想要下载语音的时间段
2. 确保聊天窗口可见且在最前面
3. 运行此脚本：osascript auto_play_wechat_voices.applescript

原理：
- 通过 UI Automation 识别微信聊天窗口中的语音消息气泡
- 逐个点击播放，触发微信从服务器下载音频
- 播放完后语音会缓存到本地数据库

注意：
- 需要给终端/脚本编辑器授予"辅助功能"权限
- 播放过程中不要操作鼠标键盘
- 如果中途中断，从断点位置继续即可
*)

on run
	-- 检查微信是否运行
	tell application "System Events"
		if not (exists process "WeChat") then
			display dialog "微信未运行，请先打开微信" buttons {"确定"} default button 1
			return
		end if
	end tell

	display dialog "请确保：1. 微信已打开目标群聊 2. 聊天窗口在最前面 3. 已翻到想下载语音的时间段。脚本将自动点击播放所有可见的语音消息" buttons {"开始", "取消"} default button 1

	if button returned of result is "取消" then
		return
	end if

	set voiceCount to 0
	set errorCount to 0

	tell application "WeChat" to activate
	delay 1

	tell application "System Events"
		tell process "WeChat"
			try
				-- 获取主聊天窗口
				set chatWindow to window 1

				-- 循环查找并播放语音消息
				repeat
					try
						-- 查找语音消息气泡
						-- 微信语音消息通常有特定的 accessibility role 或包含"秒"字样
						set voiceButtons to buttons of chatWindow whose description contains "秒" or name contains "秒"

						if (count of voiceButtons) is 0 then
							-- 没找到语音，尝试向上滚动加载更多
							display notification "未找到更多语音消息，向上滚动..." with title "微信语音播放"

							-- 模拟滚动（Page Up 或鼠标滚轮）
							key code 116 -- Page Up
							delay 2

							-- 再次查找
							set voiceButtons to buttons of chatWindow whose description contains "秒" or name contains "秒"

							if (count of voiceButtons) is 0 then
								exit repeat -- 真的没有了，退出
							end if
						end if

						-- 从上到下点击每个语音
						repeat with voiceBtn in voiceButtons
							try
								click voiceBtn
								delay 0.5 -- 等待播放开始

								-- 获取语音时长（从按钮描述提取）
								set btnDesc to description of voiceBtn
								set voiceDuration to extractDuration(btnDesc)

								if voiceDuration > 0 then
									delay (voiceDuration + 0.5) -- 等待播放完成
								else
									delay 3 -- 默认等 3 秒
								end if

								set voiceCount to voiceCount + 1
								display notification "已播放 " & voiceCount & " 条语音" with title "微信语音下载"

							on error errMsg
								set errorCount to errorCount + 1
								log "播放语音出错: " & errMsg
							end try
						end repeat

						-- 向上滚动加载更多历史消息
						key code 116 -- Page Up
						delay 2

					on error errMsg
						log "查找语音出错: " & errMsg
						exit repeat
					end try

					-- 防止无限循环
					if voiceCount > 500 then
						display dialog "已播放 500 条语音，是否继续？" buttons {"停止", "继续"} default button 1
						if button returned of result is "停止" then
							exit repeat
						end if
					end if
				end repeat

			on error errMsg
				display dialog "脚本执行出错: " & errMsg buttons {"确定"} default button 1
			end try
		end tell
	end tell

	display dialog "播放完成！共播放: " & voiceCount & " 条语音，失败: " & errorCount & " 条。现在可以运行 vchat decrypt 重新解密数据库" buttons {"确定"} default button 1
end run

-- 从描述文本提取语音时长（秒）
on extractDuration(desc)
	try
		set AppleScript's text item delimiters to """
		set parts to text items of desc
		repeat with part in parts
			if part contains "秒" then
				set AppleScript's text item delimiters to "秒"
				set numStr to text item 1 of part
				return numStr as number
			end if
		end repeat
	end try
	return 0
end extractDuration
