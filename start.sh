#!/usr/bin/env bash
# macOS / Linux launcher
cd "$(dirname "$0")" || exit 1
if [ ! -f .venv/bin/activate ]; then
    echo "First run: setting up, this takes a minute..."
    python3 -m venv .venv || { echo "Install Python 3 (with venv) first."; exit 1; }
fi
. .venv/bin/activate
python -m pip install -q -U -r requirements.txt || echo "Could not update; trying with what is installed."
exec python video_downloader_app.py "$@"
