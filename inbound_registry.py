"""Backward-compatible logical inbound registry for OMIDIRAN2.

This first migration layer groups the panel's existing per-user links into
stable inbound profiles. It deliberately does not pretend that these profiles
are independent Xray listeners: current WebSocket/XHTTP routes remain the
runtime adapters until the multi-listener engine is implemented and tested.
"""
from __future__ import annotations

import hashlib
import secrets
from datetime import datetime
from typing import Any

# Four selectable protocols for new profiles. Legacy XHTTP keys remain
# recognized only so existing saved users can be migrated without changing
# their protocol or credentials.
CREATABLE_PROTOCOLS = (
    "vless-ws", "vmess-ws", "trojan-ws", "shadowsocks-ws",
)
LEGACY_PROTOCOLS = (
    "vless-xhttp-packet-up", "vless-xhttp-stream-up",
    "vmess-xhttp-packet-up", "vmess-xhttp-stream-up",
    "trojan-xhttp-packet-up", "trojan-xhttp-stream-up",
)
SUPPORTED_PROTOCOLS = CREATABLE_PROTOCOLS + LEGACY_PROTOCOLS
DEFAULT_PROTOCOL = "vless-ws"
DEFAULT_SHADOWSOCKS_METHOD = "aes-256-gcm"
DEFAULT_PORT = 443
FINGERPRINTS = (
    "chrome", "firefox", "safari", "ios", "android", "edge",
    "360", "qq", "random", "randomized",
)
DEFAULT_FINGERPRINT = "chrome"

BUILTIN_INBOUND_SPECS = (
    {
        "id": "builtin-vless-ws",
        "remark": "VLESS · WebSocket",
        "protocol": "vless-ws",
        "path_template": "/ws/{UUID}",
    },
    {
        "id": "builtin-vmess-ws",
        "remark": "VMess · WebSocket",
        "protocol": "vmess-ws",
        "path_template": "/vmess/{UUID}",
    },
    {
        "id": "builtin-trojan-ws",
        "remark": "Trojan · WebSocket",
        "protocol": "trojan-ws",
        "path_template": "/trojan/{UUID}",
    },
    {
        "id": "builtin-shadowsocks-ws",
        "remark": "Shadowsocks · WebSocket",
        "protocol": "shadowsocks-ws",
        "path_template": "/ws/shadowsocks/{UUID}",
    },
)
BUILTIN_INBOUND_IDS = tuple(item["id"] for item in BUILTIN_INBOUND_SPECS)
BUILTIN_INBOUND_BY_PROTOCOL = {
    item["protocol"]: item["id"] for item in BUILTIN_INBOUND_SPECS
}



def normalize_protocol(value: Any) -> str:
    """Return a known protocol key; unknown legacy values fall back safely."""
    protocol = str(value or DEFAULT_PROTOCOL).strip().lower()
    aliases = {
        "xhttp-packet-up": "vless-xhttp-packet-up",
        "xhttp-stream-up": "vless-xhttp-stream-up",
        "xhttp-stream-one": "vless-xhttp-stream-up",
    }
    protocol = aliases.get(protocol, protocol)
    return protocol if protocol in SUPPORTED_PROTOCOLS else DEFAULT_PROTOCOL


def protocol_parts(protocol: Any) -> tuple[str, str, str]:
    """Return protocol family, transport and optional XHTTP mode."""
    value = normalize_protocol(protocol)
    family, suffix = value.split("-", 1)
    if suffix == "ws":
        return family, "ws", ""
    if value == "shadowsocks-ws":
        return "shadowsocks", "ws", ""
    if suffix.startswith("xhttp-"):
        return family, "xhttp", suffix.removeprefix("xhttp-")
    return "vless", "ws", ""


def ensure_builtin_inbounds(
    inbounds: dict[str, dict[str, Any]],
    links: dict[str, dict[str, Any]],
) -> bool:
    """Create the four immutable WebSocket profiles and migrate compatible links.

    Existing protocol credentials, quotas, expiry values, subscription tokens and
    traffic counters are left untouched. Only their inbound association and the
    new logical-user metadata are normalized.
    """
    changed = False
    now = datetime.now().astimezone().isoformat()

    for spec in BUILTIN_INBOUND_SPECS:
        inbound_id = spec["id"]
        protocol = spec["protocol"]
        family, transport, mode = protocol_parts(protocol)
        previous = inbounds.get(inbound_id, {})
        record = dict(previous)
        record.update({
            "id": inbound_id,
            "remark": spec["remark"],
            "protocol": protocol,
            "family": family,
            "transport": transport,
            "mode": mode or None,
            "security": "tls",
            "port": DEFAULT_PORT,
            "fingerprint": DEFAULT_FINGERPRINT,
            "alpn": "http/1.1",
            "enabled": True,
            "source": "builtin",
            "readonly": True,
            "managed_by_system": True,
            "runtime_mode": "xray-core",
            "listener_scope": "shared-ingress",
            "path_template": spec["path_template"],
            "created_at": previous.get("created_at") or now,
            "updated_at": previous.get("updated_at") or now,
        })
        if family == "shadowsocks":
            record["ss_method"] = DEFAULT_SHADOWSOCKS_METHOD
            record["ss_master_password"] = (
                previous.get("ss_master_password") or secrets.token_urlsafe(32)
            )
        else:
            record.pop("ss_method", None)
            record.pop("ss_master_password", None)
        if record != previous:
            inbounds[inbound_id] = record
            changed = True

    # One logical user may own several protocol profiles. Old users become
    # one-profile logical users without changing their public credentials.
    for uid, link in links.items():
        if not isinstance(link, dict):
            continue
        if not link.get("user_group_id"):
            link["user_group_id"] = str(uid)
            changed = True
        if "custom_uid" not in link:
            link["custom_uid"] = ""
            changed = True

        protocol = normalize_protocol(link.get("protocol"))
        builtin_id = BUILTIN_INBOUND_BY_PROTOCOL.get(protocol)
        if builtin_id and link.get("inbound_id") != builtin_id:
            link["inbound_id"] = builtin_id
            changed = True

    # A logical User has one Sub Token across all of their protocol profiles.
    # Older app versions stored it only on the first selected Inbound; migrate
    # that token to the remaining profiles without changing the token itself.
    grouped_links: dict[str, list[dict[str, Any]]] = {}
    for uid, link in links.items():
        group_id = str(link.get("user_group_id") or uid)
        grouped_links.setdefault(group_id, []).append(link)
    for group_links in grouped_links.values():
        shared_token = next(
            (str(link.get("sub_token") or "").strip() for link in group_links
             if str(link.get("sub_token") or "").strip()),
            "",
        )
        if shared_token:
            for link in group_links:
                if link.get("sub_token") != shared_token:
                    link["sub_token"] = shared_token
                    changed = True

    # Remove obsolete editable WS profiles after links have been moved to the
    # four system-managed profiles. Keep legacy XHTTP records readable.
    for inbound_id, inbound in list(inbounds.items()):
        if inbound_id in BUILTIN_INBOUND_IDS:
            continue
        protocol = normalize_protocol(inbound.get("protocol"))
        if protocol in BUILTIN_INBOUND_BY_PROTOCOL:
            inbounds.pop(inbound_id, None)
            changed = True

    return changed


def safe_port(value: Any) -> int:
    try:
        port = int(value or DEFAULT_PORT)
    except (TypeError, ValueError):
        return DEFAULT_PORT
    return port if 1 <= port <= 65535 else DEFAULT_PORT


def legacy_inbound_id(protocol: Any, port: Any = DEFAULT_PORT) -> str:
    """Stable ID so repeated restarts never duplicate migrated profiles."""
    key = f"{normalize_protocol(protocol)}|{safe_port(port)}"
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:20]
    return f"legacy-{digest}"


def _legacy_record(protocol: str, port: int, inbound_id: str) -> dict[str, Any]:
    family, transport, mode = protocol_parts(protocol)
    label_transport = "WebSocket" if transport == "ws" else f"XHTTP {mode}"
    now = datetime.now().astimezone().isoformat()
    return {
        "id": inbound_id,
        "remark": f"Legacy {family.upper()} {label_transport} · {port}",
        "protocol": protocol,
        "family": family,
        "transport": transport,
        "mode": mode or None,
        "security": "tls",
        "port": port,
        "fingerprint": DEFAULT_FINGERPRINT,
        "alpn": "",
        "enabled": True,
        "source": "legacy-migration",
        "runtime_mode": "xray-core" if transport == "ws" else "existing-relay",
        "listener_scope": "shared-ingress",
        "created_at": now,
        "updated_at": now,
    }


def migrate_legacy_links(
    links: dict[str, dict[str, Any]],
    stored_inbounds: Any = None,
) -> dict[str, dict[str, Any]]:
    """Load existing inbounds and attach old links without changing credentials.

    Existing link dictionaries are mutated only to add a missing inbound_id.
    UUID/password/subscription token/quota/expiry/traffic fields are untouched.
    """
    if isinstance(stored_inbounds, list):
        inbounds = {
            str(item.get("id")): dict(item)
            for item in stored_inbounds
            if isinstance(item, dict) and item.get("id")
        }
    elif isinstance(stored_inbounds, dict):
        inbounds = {
            str(key): dict(value)
            for key, value in stored_inbounds.items()
            if isinstance(value, dict)
        }
    else:
        inbounds = {}

    for uid, link in links.items():
        if not isinstance(link, dict):
            continue
        protocol = normalize_protocol(link.get("protocol"))
        port = safe_port(link.get("port"))
        link["protocol"] = protocol

        existing_id = str(link.get("inbound_id") or "")
        if existing_id and existing_id in inbounds:
            # Records created by the first logical-profile release used
            # "existing-relay" for every transport. WebSocket is now routed
            # through the real Xray HandlerService; XHTTP remains on its
            # existing adapter until its listener path is migrated.
            existing = inbounds[existing_id]
            family, transport, _mode = protocol_parts(protocol)
            if transport == "ws" and family in {"vless", "vmess", "trojan"}:
                existing["runtime_mode"] = "xray-core"
                existing["transport"] = "ws"
            continue

        inbound_id = legacy_inbound_id(protocol, port)
        if inbound_id not in inbounds:
            inbounds[inbound_id] = _legacy_record(protocol, port, inbound_id)
        link["inbound_id"] = inbound_id

    return inbounds


def ensure_legacy_inbound(
    inbounds: dict[str, dict[str, Any]],
    protocol: Any,
    port: Any = DEFAULT_PORT,
) -> str:
    """Find or create the deterministic compatibility profile for old APIs."""
    normalized = normalize_protocol(protocol)
    normalized_port = safe_port(port)
    inbound_id = legacy_inbound_id(normalized, normalized_port)
    if inbound_id not in inbounds:
        inbounds[inbound_id] = _legacy_record(normalized, normalized_port, inbound_id)
    return inbound_id


def create_inbound_record(payload: dict[str, Any]) -> dict[str, Any]:
    """Build a validated profile for the currently implemented relay families."""
    protocol_raw = str(payload.get("protocol") or "").strip().lower()
    if protocol_raw not in CREATABLE_PROTOCOLS:
        raise ValueError("Unsupported protocol. Choose VLESS, VMess, Trojan or Shadowsocks over WebSocket.")

    protocol = protocol_raw
    family, transport, mode = protocol_parts(protocol)
    security = str(payload.get("security") or "tls").strip().lower()
    if security != "tls":
        raise ValueError("The current public relay supports TLS termination only.")

    port = safe_port(payload.get("port"))
    try:
        requested_port = int(payload.get("port") or DEFAULT_PORT)
    except (TypeError, ValueError):
        raise ValueError("Port must be the current public ingress port 443.")
    if requested_port != DEFAULT_PORT or port != DEFAULT_PORT:
        raise ValueError("Only public ingress port 443 is available until independent inbound listeners are implemented.")

    fingerprint = str(payload.get("fingerprint") or DEFAULT_FINGERPRINT).strip().lower()
    if fingerprint not in FINGERPRINTS:
        fingerprint = DEFAULT_FINGERPRINT

    remark = str(payload.get("remark") or payload.get("name") or "").strip()[:60]
    if not remark:
        raise ValueError("Inbound name is required.")

    now = datetime.now().astimezone().isoformat()
    record = {
        "id": "in-" + secrets.token_hex(10),
        "remark": remark,
        "protocol": protocol,
        "family": family,
        "transport": transport,
        "mode": mode or None,
        "security": security,
        "port": port,
        "fingerprint": fingerprint,
        "alpn": str(payload.get("alpn") or "").strip()[:100],
        "enabled": True,
        "source": "panel",
        "runtime_mode": "xray-core" if transport == "ws" else "existing-relay",
        "listener_scope": "shared-ingress",
        "created_at": now,
        "updated_at": now,
    }
    if family == "shadowsocks":
        record["ss_method"] = DEFAULT_SHADOWSOCKS_METHOD
        # Xray requires a top-level inbound password even when multi-user
        # authentication is enabled. Keep it private and stable per inbound.
        record["ss_master_password"] = secrets.token_urlsafe(32)
    return record


def public_inbound(inbound: dict[str, Any], users: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Return a detached, safe inbound object with summary counters."""
    result = dict(inbound)
    # Never expose the internal Shadowsocks inbound master credential.
    result.pop("ss_master_password", None)
    linked_users = users or []
    logical_users = {
        str(user.get("user_group_id") or user.get("user_id") or user.get("uuid") or index)
        for index, user in enumerate(linked_users)
    }
    active_logical_users = {
        str(user.get("user_group_id") or user.get("user_id") or user.get("uuid") or index)
        for index, user in enumerate(linked_users)
        if user.get("is_allowed", user.get("active", True))
    }
    result["users_count"] = len(logical_users)
    result["active_users"] = len(active_logical_users)
    result["readonly"] = bool(inbound.get("readonly") or inbound.get("source") == "builtin")
    result["runtime_note"] = (
        "System-managed, read-only WebSocket profile using a private Xray Core listener "
        "behind the shared public TLS ingress."
    )
    return result
