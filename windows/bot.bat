@echo off
chcp 65001 >nul
cd /d "%~dp0.."
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
if not exist data mkdir data
:loop
echo [%date% %time%] bot ishga tushdi >> data\bot.log
.venv\Scripts\python -m bot.app >> data\bot.log 2>&1
echo [%date% %time%] bot to'xtadi, 15 soniyadan keyin qayta ishga tushadi >> data\bot.log
timeout /t 15 /nobreak >nul
goto loop
