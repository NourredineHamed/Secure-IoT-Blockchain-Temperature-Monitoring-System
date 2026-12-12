@echo off
REM ============================================================
REM  Secure IoT Blockchain - One-Command Start Script (Windows)
REM ============================================================
REM  Usage: start.bat
REM  Starts the FastAPI backend (REST API + WebSocket + Dashboard)
REM  then open your browser to http://localhost:8000

cd /d %~dp0

REM Check for virtual environment
IF NOT EXIST ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found.
    echo Run the following commands first:
    echo   uv venv .venv
    echo   uv pip install -r requirements.txt
    echo   uv pip install -e iotchain/
    pause
    exit /b 1
)

echo ==========================================================
echo   Secure IoT Temperature Monitoring with Blockchain
echo ==========================================================
echo   Backend : http://localhost:8000
echo   API Docs: http://localhost:8000/docs
echo   Dashboard: http://localhost:8000
echo ==========================================================
echo   Press Ctrl+C to stop.
echo ==========================================================

.venv\Scripts\python.exe -m backend.run_backend
