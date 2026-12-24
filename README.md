# OMIDIRAN2-Xray

Staging repository for the planned Xray Core migration of OMIDIRAN2.

## Migration approach

- Keep the existing FastAPI management panel, Telegram bot, authentication, and persistent state.
- Introduce Xray Core as the protocol data plane in a controlled, testable migration.
- Migrate VLESS over WebSocket first while preserving existing client-link compatibility.
- Keep other protocol handlers unchanged until their own compatibility tests pass.
- Preserve user activation, expiry, quota, IP-limit, and statistics behavior.

## Safety

This repository is a staging workspace. No production deployment or live traffic switch is performed by initializing this repository.

Do not commit credentials, private keys, tokens, generated runtime state, or user data.
