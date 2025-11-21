#!/bin/bash

# Production start script - serves frontend from backend (single port)
echo "Building frontend..."
cd /home/runner/workspace/frontend && npm run build

echo "Starting backend server (serving frontend)..."
cd /home/runner/workspace/backend && python -m uvicorn main:app --host 0.0.0.0 --port 5000
