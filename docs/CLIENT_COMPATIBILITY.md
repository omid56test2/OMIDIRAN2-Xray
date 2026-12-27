# Shadowsocks WebSocket Client Compatibility

Checked against upstream client sources on 2026-12-27.

## Generated link contract

New Shadowsocks users receive a SIP002 URI with a SIP003 `v2ray-plugin` query:

- Plugin: `v2ray-plugin`
- Mode: `websocket`
- Host: the public HTTPS hostname
- Path: `/ws/shadowsocks/{user-id}`
- TLS: enabled at the public ingress
- Mux: `0` (disabled)

The encoded `plugin` value is intentionally kept as one SIP002 query parameter. The public route in the panel must match the path embedded in the URI. The previous `/shadowsocks/{user-id}` route remains as a compatibility alias.

## Client source compatibility

| Client | SIP002 Shadowsocks | v2ray-plugin WS options | Current status |
|---|---|---|---|
| v2rayN (upstream master) | Yes | Parses `mode=websocket`, `host`, `path`, `tls`, and `mux`; mux value zero is accepted | URI format compatible |
| v2rayNG (upstream master) | Parses base SIP002 credentials | Its current `ShadowsocksFmt.kt` only special-cases a plugin containing `obfs=http`; it does not apply the `v2ray-plugin` options | Not compatible with this URI for full WS/TLS import |

Upstream references:
- v2rayN parser: https://github.com/2dust/v2rayN/blob/master/v2rayN/ServiceLib/Handler/Fmt/ShadowsocksFmt.cs
- v2rayNG parser: https://github.com/2dust/v2rayNG/blob/master/V2rayNG/app/src/main/java/com/v2ray/ang/fmt/ShadowsocksFmt.kt
- v2ray-plugin options: https://github.com/shadowsocks/v2ray-plugin/blob/master/docs/CLI.md

The v2ray-plugin documentation defines `host` as the WebSocket Host header and TLS server name, `path` as the WebSocket URL path, `tls` as TLS enablement, and `mux=0` as disabling WebSocket multiplexing. The client and server paths must match.

## Validation status

- Automated project tests validate the SIP002 URI structure, Base64 credentials, decoded plugin options, fragment, and exact WebSocket route.
- GitHub Actions also exercises the Shadowsocks WebSocket relay through the pinned Xray Core to a TCP echo endpoint.
- Source-level parser compatibility has been checked for v2rayN and v2rayNG as described above.
- A manual import and connection test in the actual desktop/mobile GUI has not yet been performed. Do not claim real-device/client-GUI validation until it is completed.

## Product scope

New Inbounds are WebSocket-only: VLESS, VMess, Trojan and Shadowsocks. HTTPUpgrade is explicitly out of scope. Existing legacy records may remain readable for backward compatibility; they do not justify adding another transport choice to the UI.
