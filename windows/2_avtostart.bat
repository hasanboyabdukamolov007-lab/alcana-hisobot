@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist "%~dp0..\.env" goto noenv
set STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup
set LAUNCHER=%STARTUP%\Alcana-bot.vbs
echo Set sh = CreateObject("WScript.Shell") > "%LAUNCHER%"
echo sh.Run """%~dp0bot.bat""", 0, False >> "%LAUNCHER%"
echo [OK] Bot Windows yonganda o'zi ishga tushadi.
echo.
echo Zaryadga ulangan paytda uyqu rejimi o'chirilmoqda...
powercfg /change standby-timeout-ac 0
powercfg /change hibernate-timeout-ac 0
powercfg /setacvalueindex SCHEME_CURRENT SUB_BUTTONS LIDACTION 0
powercfg /setactive SCHEME_CURRENT
echo [OK] Zaryadda turganda noutbuk uxlamaydi, qopqog'i yopilsa ham ishlaydi.
echo.
echo Bot ishga tushirilmoqda...
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'bot\.app|bot\.bat' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" >nul 2>nul
wscript "%LAUNCHER%"
timeout /t 10 /nobreak >nul
echo ----- data\bot.log oxiri -----
powershell -NoProfile -Command "Get-Content -Path '%~dp0..\data\bot.log' -Tail 15 -Encoding UTF8" 2>nul
echo ------------------------------
echo Telegram'da botga /start yozib tekshiring.
pause
exit /b 0
:noenv
echo [XATO] .env fayli yo'q. Avval 1_ornatish.bat ni oching.
pause
exit /b 1
