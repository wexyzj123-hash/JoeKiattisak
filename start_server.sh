#!/usr/bin/env bash
# Run CBAM AIA1 Updater on a Linux server (without Docker).
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -f server.env ]; then
  echo "Create server.env first:  cp server.env.example server.env  (then set APP_PASSWORD)"; exit 1
fi
set -a; . ./server.env; set +a
if [ -z "${APP_PASSWORD:-}" ] || [ "$APP_PASSWORD" = "change-me-to-a-long-password" ]; then
  echo "Set APP_PASSWORD in server.env"; exit 1
fi
if [ ! -f .venv/installed.ok ]; then
  python3 -m venv .venv
  .venv/bin/pip install --upgrade pip
  .venv/bin/pip install -r requirements.txt
  touch .venv/installed.ok
fi
export CBAM_SERVER=1
exec .venv/bin/python -m streamlit run app.py --server.address 0.0.0.0 --server.port "${PORT:-8501}" --server.headless true
