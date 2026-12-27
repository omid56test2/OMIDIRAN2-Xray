#!/usr/bin/env bash
set -Eeuo pipefail

truthy() {
  case "${1:-}" in
    1|true|TRUE|yes|YES|on|ON) return 0 ;;
    *) return 1 ;;
  esac
}

fail() {
  printf 'WEBPROXY startup error: %s\n' "$*" >&2
  exit 1
}

# Resolve one canonical public hostname for every generated link (Xray,
# subscriptions and Telegram WEB Proxy). Do this even when WEB Proxy is
# disabled or the MTProxy binary is unsupported on this architecture.
PUBLIC_HOST=""
if ! PUBLIC_HOST="$(python3 /app/scripts/detect-public-host.py 2>/dev/null)"; then
  PUBLIC_HOST="${PUBLIC_HOSTNAME:-${WEBPROXY_PUBLIC_HOSTNAME:-}}"
fi
if [[ -n "$PUBLIC_HOST" ]]; then
  export PUBLIC_HOSTNAME="$PUBLIC_HOST"
fi

# Telegram WEB Proxy starts automatically. Operators may explicitly opt out.
WEBPROXY_ENABLED="${WEBPROXY_ENABLED:-1}"
export WEBPROXY_ENABLED
WEBPROXY_NATIVE_RELAY="${WEBPROXY_NATIVE_RELAY:-0}"
export WEBPROXY_NATIVE_RELAY
if ! truthy "$WEBPROXY_ENABLED"; then
  exec python main.py
fi

if [[ "$(uname -m)" != "x86_64" ]]; then
  printf 'WEBPROXY notice: the official MTProxy backend requires x86_64; starting the panel without Telegram WEB Proxy.\n' >&2
  export WEBPROXY_ENABLED=0
  exec python main.py
fi
if ! truthy "$WEBPROXY_NATIVE_RELAY"; then
  [[ -x /usr/local/bin/tproxy-server ]] || fail "the Telegram WEB relay binary is missing."
fi
[[ -x /usr/local/bin/mtproto-proxy ]] || fail "the official MTProxy backend binary is missing."

if [[ -z "$PUBLIC_HOST" ]]; then
  printf 'WEBPROXY notice: no public hostname was supplied by this hosting platform; starting the panel without Telegram WEB Proxy.\n' >&2
  export WEBPROXY_ENABLED=0
  exec python main.py
fi
export WEBPROXY_PUBLIC_HOSTNAME="$PUBLIC_HOST"

source /app/scripts/resolve-webproxy-ports.sh
resolve_webproxy_ports || fail "could not allocate distinct public and internal service ports."
printf 'WEBPROXY ports: public=%s app=%s relay=%s admin=%s mtproxy=%s stats=%s\n' \
  "$PUBLIC_PORT" "$APP_PORT" "$RELAY_PORT" "$ADMIN_PORT" "$BACKEND_PORT" "$STATS_PORT"

MAX_PROFILES="${WEBPROXY_MAX_PROFILES:-32}"
CARRIER_MODE="${WEBPROXY_CARRIER_MODE:-websocket}"
BASE_PATH="${WEBPROXY_BASE_PATH:-}"
[[ -z "$BASE_PATH" ]] || fail "this panel integration supports the root Bridge only; leave WEBPROXY_BASE_PATH empty."
DATA_ROOT="${DATA_DIR:-/data}"
WEBPROXY_DIR="$DATA_ROOT/webproxy"
PROFILE_FILE="$WEBPROXY_DIR/profiles.json"
CONFIG_FILE="$WEBPROXY_DIR/config.json"
TOKEN_KEY="$WEBPROXY_DIR/token.key"
PROXY_SECRET_FILE="$WEBPROXY_DIR/proxy-secret"
PROXY_CONFIG_FILE="$WEBPROXY_DIR/proxy-multi.conf"
BACKEND_SECRET_FILE="$WEBPROXY_DIR/backend-secret"

[[ "$MAX_PROFILES" =~ ^[0-9]+$ ]] && (( MAX_PROFILES >= 1 && MAX_PROFILES <= 4096 )) || fail "WEBPROXY_MAX_PROFILES must be between 1 and 4096."
case "$CARRIER_MODE" in
  https|https-lanes|websocket|websocket-lanes) ;;
  *) fail "WEBPROXY_CARRIER_MODE must be https, https-lanes, websocket, or websocket-lanes." ;;
esac
if truthy "$WEBPROXY_NATIVE_RELAY" && [[ "$CARRIER_MODE" != "websocket" ]]; then
  fail "WEBPROXY_NATIVE_RELAY=1 currently supports WEBPROXY_CARRIER_MODE=websocket only."
fi

umask 077
mkdir -p "$WEBPROXY_DIR" /run/nginx
chmod 700 "$WEBPROXY_DIR"

# Native mode exposes exactly one fixed private MTProxy credential to the
# backend. User-specific secrets are verified and translated by FastAPI.
if truthy "$WEBPROXY_NATIVE_RELAY"; then
  if [[ ! -s "$BACKEND_SECRET_FILE" ]]; then
    python3 - "$BACKEND_SECRET_FILE" <<'PY'
import os, secrets, sys
path = sys.argv[1]
value = secrets.token_hex(16) + "\n"
fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, "w", encoding="ascii") as handle:
    handle.write(value)
    handle.flush()
    os.fsync(handle.fileno())
PY
  fi
  chmod 600 "$BACKEND_SECRET_FILE"
  export WEBPROXY_BACKEND_SECRET_FILE="$BACKEND_SECRET_FILE"
fi

SUPERVISOR_PID_FILE="$WEBPROXY_DIR/supervisor.pid"
RELOAD_REQUEST_FILE="$WEBPROXY_DIR/reload.request"
RELOAD_STATUS_FILE="$WEBPROXY_DIR/reload.status"
printf '%s\n' "$$" > "$SUPERVISOR_PID_FILE"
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

# MTProxy must know the public egress address when the container is behind
# 1:1 NAT; otherwise clients may handshake successfully but every stream stalls.
if ! WEBPROXY_NAT_INFO="$(bash /app/scripts/detect-mtproxy-nat.sh)"; then
  fail "could not determine the MTProxy NAT mapping; set WEBPROXY_NAT_INFO=local-ip:public-ip if outbound IP probes are blocked."
fi
export WEBPROXY_NAT_INFO
if [[ -n "$WEBPROXY_NAT_INFO" ]]; then
  printf 'MTProxy NAT mapping configured: %s\n' "$WEBPROXY_NAT_INFO"
else
  printf 'MTProxy NAT mapping: not required (direct public IPv4 route).\n'
fi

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
# MTProxy drops privileges to the system nobody account via -u nobody.
# Let that account traverse the private directory and read only its two
# required Telegram bootstrap files; keep all panel/profile/token files root-only.
chown nobody:nogroup "$PROXY_SECRET_FILE" "$PROXY_CONFIG_FILE"
chmod 600 "$PROXY_SECRET_FILE" "$PROXY_CONFIG_FILE"
chmod 711 "$WEBPROXY_DIR"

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
trap cleanup EXIT
trap 'exit 0' INT TERM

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
  local -a args=(/usr/local/bin/mtproto-proxy -u nobody -p "$STATS_PORT" -H "$BACKEND_PORT")
  if truthy "$WEBPROXY_NATIVE_RELAY"; then
    BACKEND_SECRET="$(tr -d '\r\n' < "$BACKEND_SECRET_FILE")"
    [[ "$BACKEND_SECRET" =~ ^[[:xdigit:]]{32}$ ]] || return 1
    args+=(-S "$BACKEND_SECRET")
  else
    load_profile_secrets || return 1
    for secret in "${PROFILE_SECRETS[@]}"; do args+=(-S "$secret"); done
  fi
  args+=(--http-stats --aes-pwd "$PROXY_SECRET_FILE" -M 1 -c 512 -C 512)
  if [[ -n "${WEBPROXY_NAT_INFO:-}" ]]; then args+=(--nat-info "$WEBPROXY_NAT_INFO"); fi
  args+=("$PROXY_CONFIG_FILE")
  local startup_log="/tmp/omid-mtproxy-startup.log"
  : > "$startup_log"
  chmod 600 "$startup_log"
  "${args[@]}" >/dev/null 2>"$startup_log" &
  MTPROXY_PID=$!
  sleep 1
  if ! kill -0 "$MTPROXY_PID" 2>/dev/null; then
    local exit_status=0
    wait "$MTPROXY_PID" 2>/dev/null || exit_status=$?
    printf 'MTProxy exited during startup (status=%s).\n' "$exit_status" >&2
    if [[ -s "$startup_log" ]]; then
      # Never expose long hexadecimal values such as client or server secrets.
      sed -E 's/[[:xdigit:]]{32,}/[redacted-hex]/g' "$startup_log" | tail -n 25 >&2
    fi
    return 1
  fi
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
  if truthy "$WEBPROXY_NATIVE_RELAY"; then
    publish_reload_status "$request_id" "ok"
    return 0
  fi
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

reload_requested=0
handle_reload() { reload_requested=1; }
trap handle_reload USR1

if ! start_mtproxy; then fail "the official MTProxy backend exited during startup."; fi
if truthy "$WEBPROXY_NATIVE_RELAY"; then
  printf 'Telegram WEB proxy: native FastAPI relay with one fixed private MTProxy backend.\n'
else
  if ! start_relay; then fail "the Telegram WEB relay did not become ready."; fi
fi

NATIVE_ROOT_UPSTREAM="$RELAY_PORT"
NATIVE_API_UPSTREAM="$RELAY_PORT"
if truthy "$WEBPROXY_NATIVE_RELAY"; then
  NATIVE_ROOT_UPSTREAM="$APP_PORT"
  NATIVE_API_UPSTREAM="$APP_PORT"
fi

rm -f /etc/nginx/sites-enabled/default
cat > /run/nginx/proxy-common.conf <<EOF
proxy_http_version 1.1;
proxy_set_header Host $PUBLIC_HOST;
proxy_set_header X-Forwarded-Host $PUBLIC_HOST;
proxy_set_header X-Forwarded-Proto https;
proxy_set_header X-Forwarded-For \$webproxy_client_ip;
proxy_set_header Upgrade \$http_upgrade;
proxy_set_header Connection \$connection_upgrade;
proxy_buffering off;
proxy_request_buffering off;
proxy_read_timeout 3600s;
proxy_send_timeout 3600s;
EOF
cat > /etc/nginx/conf.d/default.conf <<EOF
map \$http_upgrade \$connection_upgrade {
    default upgrade;
    ''      close;
}
# The hosting ingress must sanitize X-Forwarded-For. Select its left-most
# client address and pass one IP because the relay rejects proxy chains.
map \$http_x_forwarded_for \$webproxy_client_ip {
    ~^\s*([0-9A-Fa-f:.]+)(?:\s*,.*)?\s*\$ \$1;
    default \$remote_addr;
}
# Keep the dashboard independent of relay restarts. Only Telegram's bridge
# bootstrap and authenticated transport API are sent through the relay.
map \$arg_bridge \$webproxy_root_upstream {
    default 127.0.0.1:$APP_PORT;
    ~.+ 127.0.0.1:$NATIVE_ROOT_UPSTREAM;
}
server {
    listen 0.0.0.0:$PUBLIC_PORT default_server;
    server_name _;
    server_tokens off;
    access_log off;
    client_max_body_size 2m;

    # A Telegram WEB Proxy link is the only root request sent to the relay.
    location = / {
        proxy_pass http://\$webproxy_root_upstream;
        include /run/nginx/proxy-common.conf;
    }

    # The reference relay owns these same-origin carrier endpoints.
    location ^~ /api/v1/ {
        proxy_pass http://127.0.0.1:$NATIVE_API_UPSTREAM;
        include /run/nginx/proxy-common.conf;
    }

    # Dashboard pages and every ordinary panel API request bypass the relay.
    location / {
        proxy_pass http://127.0.0.1:$APP_PORT;
        include /run/nginx/proxy-common.conf;
    }
}
EOF
nginx -t
printf 'Telegram WEB Proxy gateway is ready (native=%s); public port=%s.\n' "$WEBPROXY_NATIVE_RELAY" "$PUBLIC_PORT"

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
