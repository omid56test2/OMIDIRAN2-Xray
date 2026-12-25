#!/usr/bin/env bash
set -euo pipefail

cd /home/container

export PORT="${PORT:-${SERVER_PORT:-8000}}"
export DATA_DIR="${DATA_DIR:-/home/container/data}"
export TZ="${TZ:-Asia/Tehran}"
export PYTHONUNBUFFERED=1
export XRAY_ENABLED=1
export XRAY_BINARY="${XRAY_BINARY:-/home/container/bin/xray}"
export XRAY_LOCATION_ASSET="${XRAY_LOCATION_ASSET:-/home/container/bin}"
export XRAY_WORK_DIR="${XRAY_WORK_DIR:-/tmp/omid-xray}"
export XRAY_API_ADDR="127.0.0.1:10085"
export XRAY_LISTEN_HOST="127.0.0.1"
export XRAY_LISTEN_PORT="10001"
export XRAY_WS_PATH="/vless"
export XRAY_WS_URL="ws://127.0.0.1:10001/vless"

mkdir -p "${DATA_DIR}" "${XRAY_WORK_DIR}"
test -x "${XRAY_BINARY}"
test -x "/home/container/.venv/bin/python"

echo "[pelican] Starting OMID-IRAN staging panel on port ${PORT}"
exec /home/container/.venv/bin/python /home/container/main.py
