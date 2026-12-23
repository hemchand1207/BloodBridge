@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3 -m venv .venv || goto fail
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -m pip install -r requirements.txt || goto fail
choice /M "Create an administrator (choose Y on first run)"
if not errorlevel 2 (
    "%PY%" -m flask --app app create-admin || goto fail
)
echo Open http://127.0.0.1:5000 in your browser. Press Ctrl+C to stop.
"%PY%" app.py
:fail
pause
