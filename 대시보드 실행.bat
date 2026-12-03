@echo off
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>nul && (py -3 scripts\serve_dashboard.py & goto :end)
where python >nul 2>nul && (python scripts\serve_dashboard.py & goto :end)
echo 파이썬이 없습니다. https://www.python.org/downloads/ 에서 설치한 뒤 다시 실행하세요.
pause
:end
