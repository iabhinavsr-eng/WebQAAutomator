#!/bin/bash

# Start frontend dev server in background
cd /home/runner/workspace/frontend && npm run dev &

# Run backend in foreground so background tasks can execute
cd /home/runner/workspace/backend && python -m uvicorn main:app --host 0.0.0.0 --port 8000
