#!/bin/bash
# Starts the backend and the website. Use "./start.sh --demo" to try it without accounts.
set -e
cd "$(dirname "$0")"
[ "$1" = "--demo" ] && export COUNCIL_DEMO=1

[ -d .venv ] || python3 -m venv .venv
.venv/bin/python -m pip install -q --disable-pip-version-check -r requirements.txt
[ -d frontend/node_modules ] || npm --prefix frontend ci

trap 'kill $(jobs -p) 2>/dev/null' EXIT
.venv/bin/python -m backend.main &
npm --prefix frontend run dev &
echo "Open http://localhost:5180 (press Ctrl+C to stop)"
wait
