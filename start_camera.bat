@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Creating Python virtual environment...
    py -3.11 -m venv .venv
    if errorlevel 1 (
        echo Could not find Python 3.11. Install Python 3.11 and try again.
        pause
        exit /b 1
    )
)

call ".venv\Scripts\python.exe" -m pip install --upgrade pip
call ".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo Failed to install camera bridge dependencies.
    pause
    exit /b 1
)

call ".venv\Scripts\python.exe" webcam_bridge.py
pause
