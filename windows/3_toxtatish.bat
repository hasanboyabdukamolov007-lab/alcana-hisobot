@echo off
chcp 65001 >nul
echo Bot to'xtatilmoqda...
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'bot\.app|bot\.bat' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" >nul 2>nul
echo [OK] To'xtatildi.
echo Qayta yoqish: 2_avtostart.bat yoki kompyuterni qayta yoqing.
echo Avtostartni butunlay o'chirish uchun shu faylni o'chiring:
echo %APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Alcana-bot.vbs
pause
