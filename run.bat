@echo off
setlocal
cd /d "%~dp0"
where pythonw >nul 2>nul
if not errorlevel 1 (
  start "" pythonw app.py
  exit /b 0
)

python app.py
if errorlevel 1 (
  echo.
  echo 启动失败，按任意键关闭窗口。
  pause >nul
)
