"""Canonical public hostname resolution shared by panel URL builders."""

from __future__ import annotations

import ipaddress
import os
import re
from urllib.parse import urlsplit


def configured_public_host(environ: dict[str, str] | None = None) -> str:
    """Return the hosting platform's canonical public hostname, if configured.

    PUBLIC_HOSTNAME is injected by the container entrypoint after inspecting
    supported platform metadata. It must take precedence over request Host
    headers because managed ingress proxies may rewrite those to a node name.
    """
    values = os.environ if environ is None else environ
    for key in (
        "PUBLIC_HOSTNAME",
        "WEBPROXY_PUBLIC_HOSTNAME",
        "ALTARE_PUBLIC_DOMAIN",
        "RAILWAY_PUBLIC_DOMAIN",
    ):
        raw = str(values.get(key, "") or "").strip()
        if not raw:
            continue
        raw = raw.split(",", 1)[0].strip()
        candidate = raw if "://" in raw else f"//{raw}"
        try:
            hostname = (urlsplit(candidate).hostname or "").rstrip(".").encode("idna").decode("ascii").lower()
        except (ValueError, UnicodeError):
            continue
        if not hostname or len(hostname) > 253:
            continue
        try:
            ipaddress.ip_address(hostname)
            continue
        except ValueError:
            pass
        labels = hostname.split(".")
        if len(labels) < 2:
            continue
        if any(
            not label
            or len(label) > 63
            or label.startswith("-")
            or label.endswith("-")
            or not re.fullmatch(r"[a-z0-9-]+", label)
            for label in labels
        ):
            continue
        return hostname
    return ""
