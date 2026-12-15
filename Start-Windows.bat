@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3 -m venv .venv || python -m venv .venv || goto error
)
if not exist ".venv\installed" (
    .venv\Scripts\python.exe -m pip install -r requirements.txt || goto error
    echo ready > .venv\installed
)
.venv\Scripts\python.exe run.py %*
if errorlevel 1 goto error
exit /b
:error
echo See the error above and the troubleshooting section in README.md
pause
