#!/usr/bin/env bash
# LeadFactory Backend — ein Prozess auf Port 8000 (kein Doppelstart)
set -e
cd "$(dirname "$0")"
PORT=8000

health() {
  curl -sf "http://127.0.0.1:${PORT}/api/health" >/dev/null 2>&1
}

if health; then
  echo "✅ Backend läuft bereits auf http://127.0.0.1:${PORT}"
  echo "   Nicht nochmal uvicorn starten — sonst: Address already in use"
  exit 0
fi

if lsof -ti:"$PORT" >/dev/null 2>&1; then
  echo "Port $PORT belegt, aber API antwortet nicht — räume auf …"
  lsof -ti:"$PORT" | xargs kill -9 2>/dev/null || true
  sleep 1
fi

source venv/bin/activate
echo "▶ Starte Backend auf http://127.0.0.1:${PORT} …"
exec uvicorn app.main:app --reload --host 127.0.0.1 --port "$PORT"
