#!/usr/bin/env bash
# StealthO Host Agent — start on Windows via bash (git-bash)
# Usage: bash start-host-agent.sh [port]

PORT=${1:-8912}

cd "$(dirname "$0")"

echo "================================================"
echo "  StealthO Host Agent v0.1.0"
echo "  Port: $PORT"
echo "================================================"
echo ""

# Install deps if needed
python -c "import fastapi, uvicorn, httpx" 2>/dev/null
if [ $? -ne 0 ]; then
    echo "[*] Installing dependencies..."
    pip install -r host-agent/requirements.txt
fi

echo "[*] Starting Host Agent on port $PORT..."
python host-agent/host_agent.py --port "$PORT"