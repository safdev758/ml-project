#!/usr/bin/env bash
# Start Sucèdre (sign in with admin@sucedre.local).
# Uses port 8000, or the next free one if 8000 is taken. Force one with: PORT=8050 ./start.sh
set -e
cd "$(dirname "$0")"
[ -x .venv/bin/python ] || ./setup.sh

port_free() { ! (exec 3<>/dev/tcp/127.0.0.1/"$1") 2>/dev/null; }
PORT="${PORT:-8000}"
if ! port_free "$PORT"; then
  for p in $(seq 8001 8050); do
    if port_free "$p"; then echo "Port $PORT is busy (another program), using $p instead."; PORT=$p; break; fi
  done
fi

URL="http://localhost:$PORT"
echo "Sucèdre: $URL"
( sleep 2; xdg-open "$URL" >/dev/null 2>&1 || true ) &
exec ./.venv/bin/python -m uvicorn app.backend.main:app --host 127.0.0.1 --port "$PORT"
