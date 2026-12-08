#!/bin/bash
# Double-click this file (Mac) to start NFL Market Lab and open it in your browser.
# It sets up Python packages the first time, then keeps all data fresh by itself while the window stays open.
# To stop the site: close this window (or press Control-C in it).
cd "$(dirname "$0")" || exit 1
URL="http://127.0.0.1:8000"

if curl -s -o /dev/null "$URL/health"; then          # already running: just open it
  echo "The site is already running. Opening $URL"
  open "$URL"; exit 0
fi

if [ ! -x .venv/bin/python ]; then
  echo "First start: setting up Python (one time, about a minute)..."
  python3 -m venv .venv || { echo "Python 3 is needed. Install it from https://www.python.org/downloads/"; read -r; exit 1; }
fi
REQ_HASH=$(shasum requirements.txt | cut -d' ' -f1)
if [ "$(cat .venv/.requirements-hash 2>/dev/null)" != "$REQ_HASH" ]; then
  echo "Installing packages..."
  .venv/bin/python -m pip install -q --upgrade pip
  .venv/bin/python -m pip install -q -r requirements.txt && echo "$REQ_HASH" > .venv/.requirements-hash
fi

echo "Starting NFL Market Lab at $URL"
echo "Prices, games, predictions, stats and news update automatically. Keep this window open; close it to stop."
(sleep 3; open "$URL") &
exec .venv/bin/python -m uvicorn nfl_market.api:app --host 127.0.0.1 --port 8000
