#!/usr/bin/env bash
# Stops the Arsenal system. All data is kept; install_and_run.sh starts it again.
cd "$(dirname "$0")" || exit 1
pkill -f "Arsenal-desrilize-qr/qr_scanner_gui.py" 2> /dev/null && echo "Kiosk app closed."
if ! docker compose stop; then
    echo "Docker could not stop the backend and web UI." >&2
    exit 1
fi
echo "Stopped. Data is kept. Start again with: bash install_and_run.sh"
