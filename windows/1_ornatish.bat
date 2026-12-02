@echo off
chcp 65001 >nul
cd /d "%~dp0.."
echo === Alcana hisobot boti: o'rnatish ===
echo.
set PY=
where py >nul 2>nul && set PY=py -3
if not defined PY where python >nul 2>nul && set PY=python
if not defined PY goto nopython
if not exist .venv %PY% -m venv .venv
if not exist .venv\Scripts\python.exe goto novenv
echo Kutubxonalar o'rnatilmoqda, 1-2 daqiqa...
.venv\Scripts\python -m pip install --upgrade pip -q
.venv\Scripts\python -m pip install -r requirements.txt -q
if errorlevel 1 goto nopip
if not exist data mkdir data
if exist .env goto done
copy .env.example .env >nul
echo.
echo Hozir .env fayli ochiladi. BOT_TOKEN va ADMIN_IDS ni yozing, Ctrl+S bilan saqlang va yoping.
notepad .env
:done
echo.
echo [OK] O'rnatildi. Endi 2_avtostart.bat ni oching.
pause
exit /b 0
:nopython
echo [XATO] Python topilmadi.
echo python.org/downloads saytidan Python 3.12 ni o'rnating.
echo O'rnatishda "Add python.exe to PATH" belgisini qo'ying, keyin shu faylni qayta oching.
pause
exit /b 1
:novenv
echo [XATO] Python muhiti yaratilmadi.
pause
exit /b 1
:nopip
echo [XATO] Kutubxonalar o'rnatilmadi. Internetni tekshirib, qayta oching.
pause
exit /b 1
