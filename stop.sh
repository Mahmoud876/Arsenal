#!/usr/bin/env bash
# Stops the Arsenal system. All data is kept; install_and_run.sh starts it again.
cd "$(dirname "$0")"
pkill -f "Arsenal-desrilize-qr/qr_scanner_gui.py" 2> /dev/null && echo "Kiosk app closed."
docker compose stop
echo "Stopped. Data is kept. Start again with: bash install_and_run.sh"
