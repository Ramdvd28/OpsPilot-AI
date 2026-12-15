@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Start the dashboard first with Start-Windows.bat --mode gateway
  pause
  exit /b 1
)
.venv\Scripts\python.exe verify_ps11.py
if errorlevel 1 (
  pause
  exit /b 1
)
pause
