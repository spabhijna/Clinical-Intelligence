#!/bin/bash

# Ensure we are in the project root
cd "$(dirname "$0")"

echo "Stopping any existing processes..."
./stop.sh

echo "Starting Backend (FastAPI) on port 8000..."
uv run uvicorn src.api.main:app --host 0.0.0.0 --port 8000 --log-level info &
BACKEND_PID=$!
echo $BACKEND_PID > .backend.pid

echo "Starting Frontend (HTTP Server) on port 3000..."
python3 -m http.server 3000 --directory frontend &
FRONTEND_PID=$!
echo $FRONTEND_PID > .frontend.pid

echo "✅ Both processes started successfully!"
echo "➡️  Backend is running at: http://localhost:8000"
echo "➡️  Frontend is running at: http://localhost:3000"
echo ""
echo "To stop both processes, run: ./stop.sh"
