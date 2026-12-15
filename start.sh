#!/bin/bash
set -e

echo "🚀 LeadFactory DE wird gestartet..."

# Backend
cd "$(dirname "$0")/backend"
if [ ! -d "venv" ]; then
  python3 -m venv venv
  source venv/bin/activate
  pip install -r requirements.txt
else
  source venv/bin/activate
fi

if [ ! -f ".env" ]; then
  cp .env.example .env
fi

./start-dev.sh &
BACKEND_PID=$!

# Frontend
cd "../frontend"
if [ ! -d "node_modules" ]; then
  npm install
fi
npm run dev &
FRONTEND_PID=$!

echo ""
echo "✅ LeadFactory DE läuft!"
echo "   Frontend: http://localhost:5173"
echo "   Backend:  http://localhost:8000"
echo "   API Docs: http://localhost:8000/docs"
echo ""
echo "Drücke Ctrl+C zum Beenden"

trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null" EXIT
wait
