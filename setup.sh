#!/usr/bin/env bash
# One-time setup: Python environment + packages. Run from the project folder: ./setup.sh
set -e
cd "$(dirname "$0")"
python3 -m venv .venv
./.venv/bin/pip install --upgrade pip
./.venv/bin/pip install -r requirements.txt
echo
echo "Done. Start the app with ./start.sh"
