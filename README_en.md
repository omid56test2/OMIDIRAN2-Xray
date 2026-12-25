# OMIDIRAN2-Xray

A staging workspace for introducing Xray Core as the VLESS/WebSocket data plane while preserving the existing OMIDIRAN2 FastAPI management panel.

The first migration phase targets VLESS over WebSocket only. Existing client links (/ws/{uuid}), panel authentication, Telegram management, persisted state, quotas, expiry, IP limits, traffic accounting, and speed limits are intended to remain compatible. VMess, Trojan, and XHTTP stay on their existing implementations until individually tested.

This branch is not connected to production. No live traffic is switched by repository commits.

Never commit runtime state, tokens, credentials, certificates, or private keys. Keep Xray's management API and internal listener bound to loopback.
