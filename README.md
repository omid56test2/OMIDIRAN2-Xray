# OMIDIRAN2-Xray

Staging workspace for migrating the OMIDIRAN2 panel from its custom Python VLESS/WebSocket relay to Xray Core.

## Current migration scope

- Preserve the FastAPI panel, authentication, subscriptions, Telegram bot, and /data persistence.
- Migrate VLESS over WebSocket first and keep the existing public /ws/{uuid} client links.
- Keep quota, active/expiry checks, IP limits, traffic counters, and speed limits enforced by the panel.
- Keep VMess, Trojan, and XHTTP on their existing handlers until separately migrated and tested.

## Safety

This repository is a staging environment. No production deployment, server restart, or traffic switch is performed by commits here.

Runtime state, bot tokens, credentials, private keys, and generated data must never be committed. Configure persistent storage at /data.

## Upstream source

The initial source snapshot is imported from omid56test2/OMIDIRAN2 (v3.0.0 source tree). The original Persian and English README files are retained under docs/upstream/.

## Xray Core

The migration pins a verified Xray Core release and checksum in the Docker build. The Xray API and inbound listeners must remain bound to loopback; only the existing public application entrypoint is exposed.

## Deployment

Do not deploy this staging branch to production until CI, compatibility, quota, expiry, IP-limit, and concurrent-session tests pass.
