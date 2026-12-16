@echo off
REM KIRAY2026 - Autonomous Air Defense System Launcher
cd /d "%~dp0"

if not exist "venv" (
    echo [1/4] Creating virtual environment...
    python -m venv venv
    call venv\Scripts\activate.bat
    echo [2/4] Installing dependencies...
    pip install -r requirements.txt
) else (
    call venv\Scripts\activate.bat
)

if not exist ".env" (
    copy .env.example .env > nul
    echo [3/4] Created .env from .env.example
)

echo [4/4] Launching KIRAY2026 Ground Control Station...
python -m src.app
