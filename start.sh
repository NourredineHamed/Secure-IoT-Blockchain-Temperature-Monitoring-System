#!/usr/bin/env bash
# ============================================================
#  Secure IoT Blockchain - One-Command Start Script (Linux/macOS)
# ============================================================
#  Usage: ./start.sh
#  Starts the FastAPI backend (REST API + WebSocket + Dashboard)
#  then open your browser to http://localhost:8000

set -e
cd "$(dirname "$0")"

# Check for virtual environment
if [ ! -f ".venv/bin/python" ]; then
    echo "[ERROR] Virtual environment not found."
    echo "Run the following commands first:"
    echo "  uv venv .venv"
    echo "  uv pip install -r requirements.txt"
    echo "  uv pip install -e iotchain/"
    exit 1
fi

echo "=========================================================="
echo "  Secure IoT Temperature Monitoring with Blockchain"
echo "=========================================================="
echo "  Backend : http://localhost:8000"
echo "  API Docs: http://localhost:8000/docs"
echo "  Dashboard: http://localhost:8000"
echo "=========================================================="
echo "  Press Ctrl+C to stop."
echo "=========================================================="

.venv/bin/python backend/run_backend.py
