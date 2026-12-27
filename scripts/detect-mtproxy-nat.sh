#!/usr/bin/env bash
set -Eeuo pipefail

fail() {
  printf 'MTProxy NAT detection error: %s\n' "$*" >&2
  exit 1
}

is_ipv4() {
  local value="$1" require_global="${2:-no}"
  python3 - "$value" "$require_global" <<'PY'
import ipaddress
import sys
try:
    address = ipaddress.IPv4Address(sys.argv[1])
except ipaddress.AddressValueError:
    raise SystemExit(1)
if sys.argv[2] == "global" and not address.is_global:
    raise SystemExit(1)
PY
}

# Explicit override is useful when outbound IP-echo services are blocked.
if [[ -n "${WEBPROXY_NAT_INFO:-}" ]]; then
  IFS=: read -r local_address public_address extra <<< "$WEBPROXY_NAT_INFO"
  [[ -n "$local_address" && -n "$public_address" && -z "${extra:-}" ]] || fail "WEBPROXY_NAT_INFO must be local-ip:public-ip."
  is_ipv4 "$local_address" || fail "WEBPROXY_NAT_INFO contains an invalid local IPv4 address."
  is_ipv4 "$public_address" global || fail "WEBPROXY_NAT_INFO must contain a globally routable public IPv4 address."
  printf '%s:%s\n' "$local_address" "$public_address"
  exit 0
fi

command -v ip >/dev/null 2>&1 || fail "iproute2 is missing; cannot inspect the MTProxy egress route."
local_address="$(ip -4 route get 149.154.175.50 2>/dev/null |
  awk '{ for (i = 1; i < NF; i++) if ($i == "src") { print $(i + 1); exit } }' || true)"
[[ -n "$local_address" ]] || fail "could not determine the local IPv4 address used to reach Telegram."
is_ipv4 "$local_address" || fail "the route to Telegram did not return a valid local IPv4 address."

public_address=""
for probe in https://api.ipify.org https://ifconfig.co/ip https://icanhazip.com; do
  candidate="$(curl --fail --silent --show-error --location --ipv4 --max-time 10 \
    --proto '=https' --proto-redir '=https' --tlsv1.2 "$probe" 2>/dev/null |
    tr -d '[:space:]' || true)"
  if [[ -n "$candidate" ]] && is_ipv4 "$candidate" global; then
    public_address="$candidate"
    break
  fi
done

if [[ -z "$public_address" ]]; then
  if is_ipv4 "$local_address" global; then
    printf '\n'
    exit 0
  fi
  fail "the container uses private/NAT IPv4 ($local_address), but its public egress IPv4 could not be detected; set WEBPROXY_NAT_INFO=$local_address:<public-ip>."
fi

if [[ "$local_address" == "$public_address" ]]; then
  printf '\n'
else
  printf '%s:%s\n' "$local_address" "$public_address"
fi
