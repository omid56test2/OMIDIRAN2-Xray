#!/usr/bin/env bash
set -Eeuo pipefail

truthy() {
  case "${1:-}" in
    1|true|TRUE|yes|YES|on|ON) return 0 ;;
    *) return 1 ;;
  esac
}

# Keep the existing single-process startup unchanged until an operator
# explicitly enables the Telegram WEB relay in the deployment environment.
if ! truthy "${WEBPROXY_ENABLED:-0}"; then
  exec python main.py
fi

fail() {
  printf 'WEBPROXY startup error: %s\n' "$*" >&2
  exit 1
}

[[ "$(uname -m)" == "x86_64" ]] || fail "the official MTProxy backend currently requires an x86_64 runtime."
[[ -x /usr/local/bin/tproxy-server ]] || fail "the Telegram WEB relay binary is missing."
[[ -x /usr/local/bin/mtproto-proxy ]] || fail "the official MTProxy backend binary is missing."

PUBLIC_HOST="${WEBPROXY_PUBLIC_HOSTNAME:-}"
[[ -n "$PUBLIC_HOST" ]] || fail "set WEBPROXY_PUBLIC_HOSTNAME to the lowercase public panel hostname."
PUBLIC_HOST="${PUBLIC_HOST,,}"

PUBLIC_PORT="${PORT:-8000}"
APP_PORT="${WEBPROXY_APP_PORT:-8100}"
RELAY_PORT="${WEBPROXY_RELAY_PORT:-8080}"
ADMIN_PORT="${WEBPROXY_ADMIN_PORT:-8081}"
BACKEND_PORT="${WEBPROXY_BACKEND_PORT:-2398}"
STATS_PORT="${WEBPROXY_STATS_PORT:-8888}"
MAX_PROFILES="${WEBPROXY_MAX_PROFILES:-32}"
CARRIER_MODE="${WEBPROXY_CARRIER_MODE:-websocket}"
BASE_PATH="${WEBPROXY_BASE_PATH:-}"
DATA_ROOT="${DATA_DIR:-/data}"
WEBPROXY_DIR="$DATA_ROOT/webproxy"
PROFILE_FILE="$WEBPROXY_DIR/profiles.json"
CONFIG_FILE="$WEBPROXY_DIR/config.json"
TOKEN_KEY="$WEBPROXY_DIR/token.key"
PROXY_SECRET_FILE="$WEBPROXY_DIR/proxy-secret"
PROXY_CONFIG_FILE="$WEBPROXY_DIR/proxy-multi.conf"

for port in "$PUBLIC_PORT" "$APP_PORT" "$RELAY_PORT" "$ADMIN_PORT" "$BACKEND_PORT" "$STATS_PORT"; do
  [[ "$port" =~ ^[0-9]+$ ]] || fail "all service ports must be numeric."
  (( port >= 1 && port <= 65535 )) || fail "service ports must be between 1 and 65535."
done
[[ "$MAX_PROFILES" =~ ^[0-9]+$ ]] && (( MAX_PROFILES >= 1 && MAX_PROFILES <= 4096 )) || fail "WEBPROXY_MAX_PROFILES must be between 1 and 4096."
case "$CARRIER_MODE" in
  https|https-lanes|websocket|websocket-lanes) ;;
  *) fail "WEBPROXY_CARRIER_MODE must be https, https-lanes, websocket, or websocket-lanes." ;;
esac

declare -A used_ports=()
for entry in "public:$PUBLIC_PORT" "app:$APP_PORT" "relay:$RELAY_PORT" "admin:$ADMIN_PORT" "mtproxy:$BACKEND_PORT" "stats:$STATS_PORT"; do
  name="${entry%%:*}"
  value="${entry##*:}"
  [[ -z "${used_ports[$value]:-}" ]] || fail "port $value is assigned to both $name and ${used_ports[$value]}."
  used_ports[$value]="$name"
done

umask 077
mkdir -p "$WEBPROXY_DIR" /run/nginx
chmod 700 "$WEBPROXY_DIR"

SUPERVISOR_PID_FILE="$WEBPROXY_DIR/supervisor.pid"
RELOAD_REQUEST_FILE="$WEBPROXY_DIR/reload.request"
RELOAD_STATUS_FILE="$WEBPROXY_DIR/reload.status"
printf '%s\\n' "$" > "$SUPERVISOR_PID_FILE"
chmod 600 "$SUPERVISOR_PID_FILE"

# Create a bootstrap profile on the first run. Later panel releases will
# replace this file with one profile per assigned User while preserving the
# same file contract consumed by the official relay.
python3 - "$PROFILE_FILE" "$BACKEND_PORT" "$CARRIER_MODE" "$MAX_PROFILES" <<'PY'
import json
import os
import re
import secrets
import sys
import tempfile

path, backend_port, carrier_mode, maximum = sys.argv[1:]
backend = f"127.0.0.1:{backend_port}"
maximum = int(maximum)
if os.path.exists(path):
    with open(path, "r", encoding="utf-8") as handle:
        payload = json.load(handle)
else:
    payload = {"profiles": []}

profiles = payload.get("profiles")
if not isinstance(profiles, list):
    raise SystemExit("profiles.json must contain a profiles array")
if not profiles:
    profiles = [{
        "name": "system-bootstrap",
        "secret": secrets.token_hex(16),
        "backend": backend,
        "carrier_mode": carrier_mode,
    }]

if not 1 <= len(profiles) <= maximum:
    raise SystemExit(f"profiles count must be between 1 and {maximum}")

names, secrets_seen = set(), set()
for profile in profiles:
    if not isinstance(profile, dict):
        raise SystemExit("each WEB proxy profile must be an object")
    name = str(profile.get("name") or "").strip()
    secret = str(profile.get("secret") or "").strip().lower()
    if not name or len(name) > 64 or name in names:
        raise SystemExit("WEB proxy profile names must be unique and 1-64 characters")
    if not re.fullmatch(r"(?:[0-9a-f]{32}|dd[0-9a-f]{32})", secret):
        raise SystemExit(f"profile {name!r} has an invalid MTProxy secret")
    if secret in secrets_seen:
        raise SystemExit("WEB proxy profile secrets must be unique")
    profile["name"] = name
    profile["secret"] = secret
    profile["backend"] = backend
    profile["carrier_mode"] = carrier_mode
    names.add(name)
    secrets_seen.add(secret)

payload = {"profiles": profiles}
directory = os.path.dirname(path)
fd, temporary = tempfile.mkstemp(prefix=".profiles-", dir=directory, text=True)
try:
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, separators=(",", ":"))
        handle.write("\n")
    os.chmod(temporary, 0o600)
    os.replace(temporary, path)
finally:
    if os.path.exists(temporary):
        os.unlink(temporary)
PY

if [[ ! -s "$TOKEN_KEY" ]]; then
  python3 - "$TOKEN_KEY" <<'PY'
import os, secrets, sys
path = sys.argv[1]
fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, "wb") as handle:
    handle.write(secrets.token_bytes(32))
PY
fi
chmod 600 "$PROFILE_FILE" "$TOKEN_KEY"

# Read the client-facing secrets without printing them to deployment logs.
mapfile -t PROFILE_SECRETS < <(python3 - "$PROFILE_FILE" <<'PY'
import json, sys
with open(sys.argv[1], "r", encoding="utf-8") as handle:
    for profile in json.load(handle)["profiles"]:
        print(profile["secret"])
PY
)
(("${#PROFILE_SECRETS[@]}" > 0)) || fail "no WEB proxy profiles were generated."

# Telegram's routing and AES material is refreshed at startup. The profile
# secrets remain in the private persistent file and are never logged.
curl --fail --silent --show-error --location --retry 3 --connect-timeout 10 --max-time 60 \
  --proto '=https' --proto-redir '=https' --tlsv1.2 \
  --output "$PROXY_SECRET_FILE" https://core.telegram.org/getProxySecret
curl --fail --silent --show-error --location --retry 3 --connect-timeout 10 --max-time 60 \
  --proto '=https' --proto-redir '=https' --tlsv1.2 \
  --output "$PROXY_CONFIG_FILE" https://core.telegram.org/getProxyConfig
[[ "$(wc -c < "$PROXY_SECRET_FILE" | tr -d ' ')" == "128" ]] || fail "Telegram proxy-secret download did not pass validation."
[[ "$(wc -c < "$PROXY_CONFIG_FILE" | tr -d ' ')" -ge 100 ]] || fail "Telegram proxy routing-config download did not pass validation."
grep -q '^default ' "$PROXY_CONFIG_FILE" || fail "Telegram routing config is missing its default route."
grep -q '^proxy_for ' "$PROXY_CONFIG_FILE" || fail "Telegram routing config is missing proxy_for routes."
chmod 600 "$PROXY_SECRET_FILE" "$PROXY_CONFIG_FILE"

export WEBPROXY_PUBLIC_HOSTNAME="$PUBLIC_HOST"
export WEBPROXY_BASE_PATH="$BASE_PATH"
export WEBPROXY_CARRIER_MODE="$CARRIER_MODE"
export WEBPROXY_MAX_PROFILES="$MAX_PROFILES"
export WEBPROXY_APP_PORT="$APP_PORT"
export WEBPROXY_RELAY_PORT="$RELAY_PORT"
export WEBPROXY_ADMIN_PORT="$ADMIN_PORT"
export WEBPROXY_BACKEND_PORT="$BACKEND_PORT"
export WEBPROXY_STATS_PORT="$STATS_PORT"
export WEBPROXY_DATA_DIR="$WEBPROXY_DIR"

python3 - "$CONFIG_FILE" <<'PY'
import json
import os
import sys

path = sys.argv[1]
root = os.environ["WEBPROXY_DATA_DIR"]
limits = {
    "max_header_bytes": 16384,
    "max_body_bytes": 2097152,
    "max_frame_payload": 1048576,
    "carrier_batch_bytes": 2097152,
    "max_streams_per_session": 128,
    "max_closed_stream_ids": 4096,
    "max_pending_per_session": 33554432,
    "max_pending_global": 536870912,
    "max_pending_items_per_session": 16384,
    "max_pending_items_global": 262144,
    "max_sessions_per_ip": 0,
    "max_sessions_global": 128,
    "max_streams_global": 4096,
    "max_backend_dials_in_flight": 256,
    "new_sessions_per_minute": 600,
    "new_sessions_burst": 128,
    "new_streams_per_minute": 6000,
    "new_streams_burst": 512,
    "max_bootstraps_per_ip": 0,
    "max_bootstraps_global": 512,
    "new_bootstraps_per_minute": 1200,
    "new_bootstraps_burst": 256,
    "max_profiles": int(os.environ["WEBPROXY_MAX_PROFILES"]),
}
payload = {
    "public_hostname": os.environ["WEBPROXY_PUBLIC_HOSTNAME"],
    "base_path": os.environ["WEBPROXY_BASE_PATH"],
    "listen": f"127.0.0.1:{os.environ['WEBPROXY_RELAY_PORT']}",
    "admin_listen": f"127.0.0.1:{os.environ['WEBPROXY_ADMIN_PORT']}",
    "public_upstream": f"http://127.0.0.1:{os.environ['WEBPROXY_APP_PORT']}",
    "token_key_file": os.path.join(root, "token.key"),
    "profiles_file": os.path.join(root, "profiles.json"),
    "static_routes": "exact",
    "enable_pprof": False,
    "limits": limits,
    "timeouts": {
        "backend_dial": "5s",
        "long_poll": "25s",
        "reconnect_grace": "2m",
        "bootstrap_lifetime": "2m",
        "read_header": "10s",
        "idle": "75s",
        "shutdown": "15s",
    },
}
with open(path, "w", encoding="utf-8") as handle:
    json.dump(payload, handle, ensure_ascii=False, separators=(",", ":"))
    handle.write("\n")
os.chmod(path, 0o600)
PY

APP_PID=""
MTPROXY_PID=""
RELAY_PID=""
NGINX_PID=""
cleanup() {
  for pid in "$NGINX_PID" "$RELAY_PID" "$MTPROXY_PID" "$APP_PID"; do
    if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
      kill -TERM "$pid" 2>/dev/null || true
    fi
  done
  for pid in "$NGINX_PID" "$RELAY_PID" "$MTPROXY_PID" "$APP_PID"; do
    if [[ -n "$pid" ]]; then wait "$pid" 2>/dev/null || true; fi
  done
}
trap cleanup EXIT INT TERM

# Keep the panel private. Nginx is the only container listener exposed to the
# hosting ingress; it forwards all requests through tproxy-server.
PORT="$APP_PORT" uvicorn main:app --host 127.0.0.1 --port "$APP_PORT" \
  --proxy-headers --forwarded-allow-ips=127.0.0.1 \
  --ws-ping-interval 20 --ws-ping-timeout 60 --timeout-keep-alive 75 &
APP_PID=$!

app_ready=0
for _ in $(seq 1 60); do
  if curl --silent --fail "http://127.0.0.1:$APP_PORT/health" >/dev/null; then
    app_ready=1
    break
  fi
  kill -0 "$APP_PID" 2>/dev/null || fail "the panel application exited during startup."
  sleep 1
done
(( app_ready == 1 )) || fail "the panel application did not become healthy."

load_profile_secrets() {
  mapfile -t PROFILE_SECRETS < <(python3 - "$PROFILE_FILE" <<'PY'
import json, sys
with open(sys.argv[1], "r", encoding="utf-8") as handle:
    for profile in json.load(handle)["profiles"]:
        print(profile["secret"])
PY
  )
  ((${#PROFILE_SECRETS[@]} > 0)) || return 1
}

start_mtproxy() {
  load_profile_secrets || return 1
  local -a args=(/usr/local/bin/mtproto-proxy -u nobody -p "$STATS_PORT" -H "$BACKEND_PORT")
  for secret in "$@PROFILE_SECRETS[@]}"; do args+=(-S "$secret"); done
  args+=(--aes-pwd "$PROXY_SECRET_FILE" "$PROXY_CONFIG_FILE" -M 1 -C 4096)
  if [[ -n "$@WEBPROXY_NAT_INFO:-}" ]]; then args+=(--nat-info "$WEBPROXY_NAT_INFO"); fi
  "${args[@]}" >/dev/null 2>&1 &
  MTPROXY_PID=$!
  sleep 1
  kill -0 "$MTPROXY_PID" 2>/dev/null
}

start_relay() {
  /usr/local/bin/tproxy-server -config "$CONFIG_FILE" -profiles-file "$PROFILE_FILE" &
  RELAY_PID=$!
  local ready=0
  for _ in $(seq 1 30); do
    if curl --silent --fail "http://127.0.0.1:$ADMIN_PORT/readyz" >/dev/null; then
      ready=1
      break
    fi
    kill -0 "$RELAY_PID" 2>/dev/null || return 1
    sleep 1
  done
  (( ready == 1 ))
}

stop_child() {
  local pid="$1"
  [[ -n "$pid" ]] || return 0
  if kill -0 "$pid" 2>/dev/null; then
    kill -TERM "$pid" 2>/dev/null || true
    wait "$pid" 2>/dev/null || true
  fi
}

publish_reload_status() {
  local request_id="$1" result="$2"
  local tmp="$RELOAD_STATUS_FILE.tmp"
  printf '%s %s\n' "$request_id" "$result" > "$tmp"
  chmod 600 "$tmp"
  mv -f "$tmp" "$RELOAD_STATUS_FILE"
}

reload_webproxy_services() {
  local request_id="$1"
  stop_child "$RELAY_PID"
  stop_child "$MTPROXY_PID"
  RELAY_PID=""
  MTPROXY_PID=""
  if ! start_mtproxy; then
    publish_reload_status "$request_id" "error-mtproxy"
    return 1
  fi
  if ! start_relay; then
    stop_child "$MTPROXY_PID"
    MTPROXY_PID=""
    publish_reload_status "$request_id" "error-relay"
    return 1
  fi
  publish_reload_status "$request_id" "ok"
  return 0
}

APP_PID=""
MTPROXY_PID=""
RELAY_PID=""
NGINX_PID=""
cleanup() {
  for pid in "$NGINX_PID" "$RELAY_PID" "$MTPROXY_PID" "$APP_PID"; do
    if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
      kill -TERM "$pid" 2>/dev/null || true
    fi
  done
  for pid in "$NGINX_PID" "$RELAY_PID" "$MTPROXY_PID" "$APP_PID"; do
    if [[ -n "$pid" ]]; then wait "$pid" 2>/dev/null || true; fi
  done
}
trap cleanup EXIT
trap 'exit 0' INT TERM
reload_requested=0
handle_reload() { reload_requested=1; }
trap handle_reload USR1

if ! start_mtproxy; then fail "the official MTProxy backend exited during startup."; fi
if ! start_relay; then fail "the Telegram WEB relay did not become ready."; fi

rm -f /etc/nginx/sites-enabled/default
cat > /etc/nginx/conf.d/default.conf <<EOF
map \$http_upgrade \$connection_upgrade {
    default upgrade;
    ''      close;
}
# The hosting ingress must sanitize X-Forwarded-For. Select its left-most
# client address and pass one IP because the relay rejects proxy chains.
map \$http_x_forwarded_for \$webproxy_client_ip {
    ~^\s*([0-9A-Fa-f:.]+)(?:\s*,.*)?\s*$ \$1;
    default \$remote_addr;
}
server {
    listen 0.0.0.0:$PUBLIC_PORT default_server;
    server_name _;
    server_tokens off;
    access_log off;
    client_max_body_size 2m;

    location / {
        proxy_pass http://127.0.0.1:$RELAY_PORT;
        proxy_http_version 1.1;
        proxy_set_header Host \$http_host;
        proxy_set_header X-Forwarded-Host \$http_host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For \$webproxy_client_ip;
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection \$connection_upgrade;
        proxy_buffering off;
        proxy_request_buffering off;
        proxy_read_timeout 3600s;
        proxy_send_timeout 3600s;
    }
}
EOF
nginx -t
printf 'Telegram WEB relay is ready on the private relay listener; public gateway port=%s.\n' "$PUBLIC_PORT"

nginx -g 'daemon off;' &
NGINX_PID=$!

# Only the relay and MTProxy backend are restarted when profiles are changed.
while true; do
  if (( reload_requested )); then
    reload_requested=0
    request_id="$(cat "$RELOAD_REQUEST_FILE" 2>/dev/null || true)"
    if [[ -n "$request_id" ]]; then
      reload_webproxy_services "$request_id" || true
    fi
  fi

  for child_pid in "$APP_PID" "$MTPROXY_PID" "$RELAY_PID" "$NGINX_PID"; do
    if [[ -n "$child_pid" ]] && ! kill -0 "$child_pid" 2>/dev/null; then
      child_status=1
      wait "$child_pid" 2>/dev/null || child_status=$?
      exit "$child_status"
    fi
  done
  sleep 0.25
done
