#!/bin/bash

# Ensure we are in the project root
cd "$(dirname "$0")"

echo "Stopping Backend..."
if [ -f .backend.pid ]; then
    kill -9 $(cat .backend.pid) 2>/dev/null
    rm .backend.pid
    echo "Backend stopped using PID file."
else
    # Fallback to clearing port 8000
    lsof -ti tcp:8000 | xargs kill -9 2>/dev/null
    echo "Backend port 8000 cleared."
fi

echo "Stopping Frontend..."
if [ -f .frontend.pid ]; then
    kill -9 $(cat .frontend.pid) 2>/dev/null
    rm .frontend.pid
    echo "Frontend stopped using PID file."
else
    # Fallback to clearing port 3000
    lsof -ti tcp:3000 | xargs kill -9 2>/dev/null
    echo "Frontend port 3000 cleared."
fi

# Extra safety net just to be absolutely sure no rogue uvicorn/http.server is lingering
lsof -ti tcp:8000 | xargs kill -9 2>/dev/null
lsof -ti tcp:3000 | xargs kill -9 2>/dev/null

echo "✅ All processes stopped completely."
