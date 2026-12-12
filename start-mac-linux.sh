#!/usr/bin/env bash
# AGRI INTELLIGENCE - local launcher for macOS/Linux. Run: ./start-mac-linux.sh
set -euo pipefail
cd "$(dirname "$0")"
command -v node >/dev/null || { echo "Node.js not found: install LTS from https://nodejs.org"; exit 1; }
command -v python3 >/dev/null || { echo "Python 3.11+ not found"; exit 1; }
node -e "const [a,b]=process.versions.node.split('.').map(Number);process.exit(a>22||(a===22&&b>=12)||(a===20&&b>=19)?0:1)" \
  || { echo "Node $(node -v) is too old: Vite needs 20.19+ or 22.12+"; exit 1; }
[ -x backend/.venv/bin/python ] || python3 -m venv backend/.venv
backend/.venv/bin/python -m pip install -q -r backend/requirements.txt
[ -f backend/.env ] || cp backend/.env.example backend/.env
[ -f frontend/.env.local ] || cp frontend/.env.example frontend/.env.local
(cd frontend && npm install --no-audit --no-fund)
(cd backend && .venv/bin/python -m uvicorn app.main:app --reload --port 8000) &
API_PID=$!
trap 'kill $API_PID 2>/dev/null' EXIT
echo "API: http://localhost:8000/docs   App: http://localhost:5173   (Ctrl+C stops both)"
cd frontend && npm run dev
