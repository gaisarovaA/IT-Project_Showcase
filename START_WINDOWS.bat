@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ==========================================
echo   ВИТРИНА ИТ-ПРОЕКТОВ — запуск
 echo ==========================================
where py >nul 2>nul
if %errorlevel%==0 (
  start "" http://127.0.0.1:8000
  py app.py
) else (
  start "" http://127.0.0.1:8000
  python app.py
)
pause
