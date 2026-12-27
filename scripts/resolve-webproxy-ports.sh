#!/usr/bin/env bash
# Assign distinct container ports while respecting the hosting platform's PORT.
# Explicit WEBPROXY_*_PORT overrides are validated; omitted ports are selected
# automatically, falling back into a private high-port range on collisions.

_webproxy_normalize_port() {
  local raw="${1:-}"
  local number
  [[ "$raw" =~ ^[0-9]{1,5}$ ]] || return 1
  number=$((10#$raw))
  (( number >= 1 && number <= 65535 )) || return 1
  printf '%s' "$number"
}

resolve_webproxy_ports() {
  local raw normalized var service env_name default entry candidate
  local -a specs=(
    "APP_PORT|app|WEBPROXY_APP_PORT|8100"
    "RELAY_PORT|relay|WEBPROXY_RELAY_PORT|8080"
    "ADMIN_PORT|admin|WEBPROXY_ADMIN_PORT|8081"
    "BACKEND_PORT|mtproxy|WEBPROXY_BACKEND_PORT|2398"
    "STATS_PORT|stats|WEBPROXY_STATS_PORT|8888"
  )

  raw="${PORT:-8000}"
  normalized="$(_webproxy_normalize_port "$raw")" || {
    printf 'WEBPROXY startup error: public PORT must be an integer from 1 to 65535.\n' >&2
    return 1
  }
  PUBLIC_PORT="$normalized"
  declare -gA WEBPROXY_USED_PORTS=()
  WEBPROXY_USED_PORTS["$PUBLIC_PORT"]="public"

  # Reserve all explicitly configured internal ports first. This means a
  # custom value is never silently changed to accommodate a default port.
  for entry in "${specs[@]}"; do
    IFS='|' read -r var service env_name default <<< "$entry"
    raw="${!env_name:-}"
    [[ -n "$raw" ]] || continue
    normalized="$(_webproxy_normalize_port "$raw")" || {
      printf 'WEBPROXY startup error: %s must be an integer from 1 to 65535.\n' "$env_name" >&2
      return 1
    }
    if [[ -n "${WEBPROXY_USED_PORTS[$normalized]:-}" ]]; then
      printf 'WEBPROXY startup error: configured port %s for %s conflicts with %s.\n' \
        "$normalized" "$service" "${WEBPROXY_USED_PORTS[$normalized]}" >&2
      return 1
    fi
    printf -v "$var" '%s' "$normalized"
    WEBPROXY_USED_PORTS["$normalized"]="$service"
  done

  # Fill unset ports with their familiar defaults. If the host's public PORT
  # occupies one of them, select the first free port in the private range.
  for entry in "${specs[@]}"; do
    IFS='|' read -r var service env_name default <<< "$entry"
    [[ -n "${!var:-}" ]] && continue
    candidate="$(_webproxy_normalize_port "$default")" || return 1
    if [[ -n "${WEBPROXY_USED_PORTS[$candidate]:-}" ]]; then
      candidate=""
      for raw in {18000..18999}; do
        if [[ -z "${WEBPROXY_USED_PORTS[$raw]:-}" ]]; then
          candidate="$raw"
          break
        fi
      done
      if [[ -z "$candidate" ]]; then
        printf 'WEBPROXY startup error: no free internal port is available for %s.\n' "$service" >&2
        return 1
      fi
    fi
    printf -v "$var" '%s' "$candidate"
    WEBPROXY_USED_PORTS["$candidate"]="$service"
  done

  export WEBPROXY_APP_PORT="$APP_PORT"
  export WEBPROXY_RELAY_PORT="$RELAY_PORT"
  export WEBPROXY_ADMIN_PORT="$ADMIN_PORT"
  export WEBPROXY_BACKEND_PORT="$BACKEND_PORT"
  export WEBPROXY_STATS_PORT="$STATS_PORT"
  export PORT="$PUBLIC_PORT"
}
