-- 微信语音自动播放脚本
-- 使用方法：
-- 1. 在微信 Mac 版打开目标群聊，翻到想要下载语音的时间段
-- 2. 确保聊天窗口可见且在最前面
-- 3. 运行此脚本：osascript auto_play_wechat_voices_fixed.applescript

on run
	-- 检查微信是否运行
	tell application "System Events"
		if not (exists process "WeChat") then
			display dialog "微信未运行，请先打开微信" buttons {"OK"} default button 1
			return
		end if
	end tell

	display dialog "请确保微信已打开目标群聊且窗口在最前面，脚本将自动播放可见的语音消息" buttons {"开始", "取消"} default button 1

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
				set chatWindow to window 1

				repeat
					try
						-- 查找包含"秒"字样的按钮（语音消息）
						set voiceButtons to buttons of chatWindow whose description contains "秒"

						if (count of voiceButtons) is 0 then
							display notification "未找到语音消息，向上滚动" with title "微信语音播放"
							key code 116 -- Page Up
							delay 2

							set voiceButtons to buttons of chatWindow whose description contains "秒"
							if (count of voiceButtons) is 0 then
								exit repeat
							end if
						end if

						-- 点击播放每个语音
						repeat with voiceBtn in voiceButtons
							try
								click voiceBtn
								delay 0.5

								set voiceCount to voiceCount + 1
								set notifMsg to "已播放 " & (voiceCount as string) & " 条语音"
								display notification notifMsg with title "微信语音播放"

								delay 3 -- 等待播放完成

							on error errMsg
								set errorCount to errorCount + 1
							end try
						end repeat

						-- 向上滚动加载更多
						key code 116
						delay 2

					on error errMsg
						exit repeat
					end try

					if voiceCount > 500 then
						display dialog "已播放 500 条语音，是否继续？" buttons {"停止", "继续"} default button 1
						if button returned of result is "停止" then
							exit repeat
						end if
					end if
				end repeat

			on error errMsg
				display dialog "脚本执行出错" buttons {"OK"} default button 1
			end try
		end tell
	end tell

	set resultMsg to "播放完成！共播放 " & (voiceCount as string) & " 条，失败 " & (errorCount as string) & " 条。现在可以运行 vchat decrypt"
	display dialog resultMsg buttons {"OK"} default button 1
end run
