#!/bin/sh
# Start PM Job Hunt on http://127.0.0.1:8788 (reuses a running instance) and open it.
cd "$(dirname "$0")"
URL="http://127.0.0.1:${PORT:-8788}"
if curl -s -o /dev/null "$URL/api/bootstrap"; then
  echo "Already running at $URL"
else
  nohup python3 server.py > data/server.log 2>&1 &
  sleep 1
  echo "Started at $URL (log: data/server.log)"
fi
open "$URL" 2>/dev/null || true
