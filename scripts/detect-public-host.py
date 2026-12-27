#!/usr/bin/env python3
"""Detect the public HTTPS hostname supplied by the hosting platform."""
from __future__ import annotations

import ipaddress
import os
import re
import sys
from urllib.parse import urlsplit


def normalize_hostname(value: str | None) -> str:
    raw = str(value or "").strip()
    if not raw:
        return ""
    candidate = raw if "://" in raw else f"//{raw}"
    try:
        hostname = urlsplit(candidate).hostname or ""
        hostname = hostname.rstrip(".").encode("idna").decode("ascii").lower()
        ipaddress.ip_address(hostname)
    except (ValueError, UnicodeError):
        # urlsplit().hostname raises ValueError for malformed bracket/port input.
        try:
            hostname = urlsplit(candidate).hostname or ""
            hostname = hostname.rstrip(".").encode("idna").decode("ascii").lower()
        except (ValueError, UnicodeError):
            return ""
    if not hostname or len(hostname) > 253:
        return ""
    if re.fullmatch(r"[0-9.]+", hostname):
        return ""
    labels = hostname.split(".")
    if len(labels) < 2:
        return ""
    for label in labels:
        if (
            not label or len(label) > 63
            or label.startswith("-") or label.endswith("-")
            or not re.fullmatch(r"[a-z0-9-]+", label)
        ):
            return ""
    return hostname


def detect_public_hostname() -> str:
    # Explicit override first; otherwise use values injected by the host.
    candidates = (
        os.environ.get("PUBLIC_HOSTNAME"),
        os.environ.get("WEBPROXY_PUBLIC_HOSTNAME"),
        os.environ.get("ALTARE_PUBLIC_DOMAIN"),
        os.environ.get("ALTARE_URL"),
        os.environ.get("RAILWAY_PUBLIC_DOMAIN"),
        os.environ.get("RAILWAY_STATIC_URL"),
        os.environ.get("RENDER_EXTERNAL_HOSTNAME"),
        os.environ.get("RENDER_EXTERNAL_URL"),
    )
    for candidate in candidates:
        hostname = normalize_hostname(candidate)
        if not hostname:
            continue
        # ALTARE_URL may point at an internal regional node (for example
        # nl-ams05.altare.global:28943), not the app's public gateway domain.
        # Altare's public app domains use the dedicated *.go.altare.global zone.
        if candidate == os.environ.get("ALTARE_URL") and not hostname.endswith(".go.altare.global"):
            continue
        return hostname

    # Stable public hostname assigned to this OMIDIRAN deployment on Altare.
    return "omid-iran.go.altare.global"


if __name__ == "__main__":
    hostname = detect_public_hostname()
    if not hostname:
        print(
            "No supported public hostname found "
            "(expected ALTARE_URL or RAILWAY_PUBLIC_DOMAIN).",
            file=sys.stderr,
        )
        raise SystemExit(1)
    print(hostname)
