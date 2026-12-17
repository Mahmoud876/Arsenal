#!/usr/bin/env bash
# =============================================================================
#  Arsenal system - one command install and run (Linux / macOS)
#      bash install_and_run.sh
#
#  First run: creates passwords, builds everything (10-20 min, needs internet),
#             installs the kiosk app, then starts it all.
#  Later runs: just starts everything. Data is always kept.
#
#  Needs: Docker (running) and Python 3.9+ with tkinter and venv.
#  The kiosk's QR reader also needs the zbar library:
#     Debian/Ubuntu: sudo apt install python3-tk python3-venv libzbar0
#     macOS:         brew install zbar python-tk
#  Optional: NO_KIOSK=1 or NO_BROWSER=1 to skip those steps.
# =============================================================================
set -e
cd "$(dirname "$0")"

echo "=================================================="
echo "  Arsenal system - install and run"
echo "=================================================="

echo "[1/6] Checking Docker..."
if ! docker info > /dev/null 2>&1; then
    echo "  Docker is not running. Start Docker, then run this again."
    exit 1
fi
echo "  OK"

echo "[2/6] Settings and passwords (created only on the first run)..."
secret() { LC_ALL=C tr -dc 'A-Za-z0-9' < /dev/urandom | head -c "$1" || true; }
if [ ! -f .env ]; then
    sed -e "s/^ADMIN_PASSWORD=change-me/ADMIN_PASSWORD=$(secret 12)/" \
        -e "s/^SECRET_KEY=change-me/SECRET_KEY=$(secret 40)/" \
        -e "s/^KIOSK_API_KEY=change-me/KIOSK_API_KEY=$(secret 32)/" \
        -e "s/^POSTGRES_PASSWORD=change-me/POSTGRES_PASSWORD=$(secret 24)/" \
        .env.example > .env
    chmod 600 .env
    echo "  Created .env with new random passwords."
fi
env_value() { grep "^$1=" .env | head -1 | cut -d= -f2-; }
api_port=${ARSENAL_API_PORT:-$(env_value ARSENAL_API_PORT)}
api_port=${api_port:-8000}
if [ ! -f Arsenal-desrilize-qr/kiosk.env ]; then
    sed -e "s|^API_URL=http://localhost:8000|API_URL=http://localhost:$api_port|" \
        -e "s/^KIOSK_API_KEY=change-me/KIOSK_API_KEY=$(env_value KIOSK_API_KEY)/" \
        Arsenal-desrilize-qr/kiosk.env.example > Arsenal-desrilize-qr/kiosk.env
    echo "  Created Arsenal-desrilize-qr/kiosk.env."
fi

echo "[3/6] Building and starting the backend and web UI..."
echo "  First run downloads about 3 GB and takes 10-20 minutes. Later runs are quick."
docker compose up -d --build --remove-orphans

echo "[4/6] Waiting for the system to be ready..."
ui_port=${ARSENAL_UI_PORT:-$(env_value ARSENAL_UI_PORT)}
ui_url="http://localhost:${ui_port:-8080}"
for url in "http://localhost:$api_port/health" "$ui_url/"; do
    for i in $(seq 1 100); do
        curl -sf "$url" > /dev/null && break
        if [ "$i" = 100 ]; then echo "  The system did not start in time. Details: docker compose logs web"; exit 1; fi
        sleep 3
    done
done
echo "  Web UI:  $ui_url"
echo "  API:     http://localhost:$api_port/docs"

echo "[5/6] Kiosk app (camera)..."
PY=""
for candidate in python3 python; do
    if command -v "$candidate" > /dev/null &&
       "$candidate" -c "import sys, tkinter, venv; sys.exit(0 if sys.version_info >= (3, 9) else 1)" 2> /dev/null; then
        PY="$candidate"; break
    fi
done
if [ -z "$PY" ]; then
    echo "  Python 3.9+ with tkinter and venv was not found, so the kiosk app was skipped (see the top of this file)."
else
    [ -x .kiosk-venv/bin/python ] || "$PY" -m venv .kiosk-venv
    if ! cmp -s Arsenal-desrilize-qr/requirements.txt .kiosk-venv/installed-requirements.txt; then
        echo "  Installing kiosk packages..."
        .kiosk-venv/bin/python -m pip install --quiet --disable-pip-version-check -r Arsenal-desrilize-qr/requirements.txt
        cp Arsenal-desrilize-qr/requirements.txt .kiosk-venv/installed-requirements.txt
    fi
    if ! .kiosk-venv/bin/python -c "from pyzbar import pyzbar" 2> /dev/null; then
        echo "  The QR reader needs the zbar library (see the top of this file). Kiosk skipped."
    elif [ -n "$NO_KIOSK" ]; then
        echo "  Skipped (NO_KIOSK is set)."
    else
        nohup .kiosk-venv/bin/python Arsenal-desrilize-qr/qr_scanner_gui.py > kiosk.log 2>&1 &
        echo "  Kiosk window started (log: kiosk.log). Settings: Arsenal-desrilize-qr/kiosk.env"
    fi
fi

echo "[6/6] Opening the web UI..."
if [ -z "$NO_BROWSER" ]; then
    (command -v xdg-open > /dev/null && xdg-open "$ui_url") ||
    (command -v open > /dev/null && open "$ui_url") || true
fi

echo "=================================================="
echo "  Running. To stop everything: bash stop.sh"
echo "=================================================="
