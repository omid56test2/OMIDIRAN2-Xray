# OMIDIRAN2 Inbounds, Users, and Telegram WEB Proxy Plan

Branch: `staging/inbounds-ws-validation`  
Base: `xray-migration`

## Current implementation status

- Persistent Inbounds and deterministic migration are implemented. Existing protocol credentials, UUIDs, Trojan/SS passwords, subscription tokens, quotas, expiry values and traffic counters are preserved during migration.
- Exactly four system-managed Inbounds are seeded at startup: VLESS-WS, VMess-WS, Trojan-WS and Shadowsocks-WS. They have stable IDs, TLS on the shared public port 443, fixed public WebSocket paths and read-only metadata.
- The authenticated `GET /api/inbounds` endpoint returns only those four built-in profiles. Create, edit, enable/disable and delete operations on `/api/inbounds` are rejected with HTTP 403. The dashboard renders centered, responsive read-only detail cards; it does not offer Inbound creation or mutation controls.
- Legacy XHTTP records and routes remain readable for backward compatibility. They are not shown as selectable new Inbounds. New user creation accepts only the four built-in WebSocket protocols. HTTPUpgrade is explicitly out of scope.
- One logical User may own any combination of the four Inbounds. Each selected Inbound receives its own protocol-specific profile record and credential, all linked by one `user_group_id`. The user can add another built-in Inbound later or remove an individual profile while retaining at least one.
- Shared user identity and policy settings (label, custom UID, note, quota limit, expiry, IP limit and speed limit) are synchronized across that user's profiles. Enable/disable state and traffic counters remain per profile. The UI shows the separate per-profile usage values.
- The optional custom UID is a unique, case-insensitive Xray StatsService identity (Xray user `email`) and is also added to the client profile remark. The real VLESS/VMess UUID, Trojan password and Shadowsocks password remain generated independently and securely.
- The generic `client_link` field identifies the real generated link for all protocols. The old `vless_link` response field remains as a backwards-compatible alias and must not be used to infer the protocol.
- Xray Core dynamically creates private loopback listeners and reconciles each profile using HandlerService. CI smoke tests exercise all four protocol clients through WebSocket to a TCP echo endpoint.
- Shadowsocks uses classic AEAD `aes-256-gcm` and SIP002 links with explicit `v2ray-plugin` options: `mode=websocket`, public `host`, `/ws/shadowsocks/{UUID}` path, `tls` and `mux=0`. The matching public WebSocket route is registered; the older `/shadowsocks/{UUID}` route remains as a compatibility alias.
- The public Inbound detail cards display host, public port, WebSocket transport, TLS/SNI, fingerprint, ALPN, authentication/encryption mode, exact public path template and the Shadowsocks plugin/cipher settings where applicable.
- All public profiles use the current Altare HTTPS/443 ingress. Xray API and private listeners remain loopback-only; Docker exposes only the management app port 8000.

## Backward compatibility

- Existing `/data/gateway_state.json`, `LINKS`, `SUBS`, UUIDs, passwords, usage counters and public subscription paths remain supported.
- Existing link records are assigned to the matching built-in WebSocket Inbound at startup without regenerating credentials or resetting traffic.
- Old XHTTP records remain associated with their legacy adapter and are not rewritten as WebSocket profiles.
- Legacy `/api/links` endpoints remain available for existing consumers, but new link creation is routed through one of the four fixed built-in WebSocket Inbounds. Unsupported transports are rejected.

## Inbound profiles

The only selectable new Inbounds are:

1. VLESS + WebSocket
2. VMess + WebSocket
3. Trojan + WebSocket
4. Shadowsocks + WebSocket

They are seeded automatically, have stable IDs and are read-only. Their protocol, transport, TLS, public port, host/path contract and Shadowsocks cipher cannot be changed through the panel API or dashboard. Creating future custom Inbounds is a separate planned feature and is not part of this phase.

## Users

- The Add User form allows selecting one or more of the four built-in Inbounds.
- Each selected protocol gets its own client credential and link under one logical User. The user can add any unassigned Inbound from the same user card later.
- Custom UID / Xray Stats tag is optional, unique across logical users and at most 64 characters. It is not the protocol UUID or password.
- Label, custom UID, note, quota limit, expiry, IP limit and speed limit are synchronized across the User's protocol profiles.
- Traffic counters, individual profile activation, link/QR sharing, per-profile deletion and usage reset remain per profile. Users cannot be left with zero profiles; deleting the logical User removes all of its profiles.
- The UI displays each profile's protocol name, Inbound, resolved WebSocket path, profile UUID, usage and expiry. It uses `client_link` for copy/QR actions, retaining the old API alias only for compatibility.

## Telegram WEB proxy

Telegram WEB is a distinct MTProxy carrier. It is not equivalent to ordinary HTTP CONNECT, SOCKS5, or the existing `/proxy/{target_url:path}` endpoint. It remains a separate, unimplemented future feature.

Reference implementation and protocol:
- https://github.com/telegramdesktop/tproxy-server
- https://github.com/telegramdesktop/tproxy-server/blob/master/PROTOCOL.md

Before enabling it in the panel, verify hosting constraints: public TLS hostname, trusted TLS termination, route handling for the bridge and carrier endpoints, a private stock MTProxy backend, bounded relay/session resources, and secret-safe link generation. Do not accept a client-selected upstream host; the relay must use a configured private backend. Do not expose the backend MTProxy port publicly.

## UI preservation rules

- Preserve existing HTML theme tokens, dashboard CSS, logo, fonts, language handling, light/dark modes, mobile behavior and both skin injectors.
- Reuse existing dashboard components and visual patterns. The new Inbounds cards are centered, use a responsive two-column desktop / single-column mobile layout, and wrap long host/path values rather than clipping them.
- Keep stable IDs or provide compatibility aliases for existing JavaScript loaders and timers.
- Do not expose Inbound create/edit/delete controls in the Inbounds view.

## Validation and release gates

1. **Data migration:** verify all four built-in profiles are seeded idempotently; legacy users keep credentials, subscriptions, quota, expiry and counters; XHTTP records remain readable.
2. **Users API:** create one logical user with multiple Inbounds, add later Inbounds, reject duplicates/unknown IDs, synchronize shared policy fields and keep protocol-specific links correct.
3. **Protocol correctness:** verify VLESS, VMess, Trojan and Shadowsocks all use their own URI scheme and WebSocket route; in particular, Shadowsocks must generate `ss://`, never `vless://`.
4. **Read-only Inbounds:** confirm POST/PATCH/DELETE return 403 and only the four built-in profiles appear in the selector.
5. **Dashboard:** run inline JavaScript syntax checks and verify responsive, unclipped Inbound detail cards and grouped User cards.
6. **Staging:** build and test the Docker image, then create a new Altare Docker App with a separate empty `/data` volume, distinct admin credentials and no Production bot token/state. Verify public TLS/WebSocket ingress and manual v2rayN import/connectivity.
7. **Production:** do not merge the Draft PR, switch traffic or modify the Production app/data volume until staging passes panel login, persistence, real client tests, quota/expiry/IP-limit/concurrency and load checks.

## Non-goals

- No Production deployment from this branch.
- No HTTPUpgrade support or selectable HTTPUpgrade options.
- No new XHTTP profiles; old XHTTP data remains read-only compatibility.
- No Telegram WEB implementation in this phase.
- No claim that public edge TLS/WebSocket connectivity is validated until it is tested through the actual Altare staging hostname.


## User-level Subscription and Local UI Preview

In the local-preview User Manager iteration, every logical User has one shared Sub Token and one subscription URL. The URL returns a single base64 subscription containing every active VLESS, VMess, Trojan and Shadowsocks profile assigned to that User. Older records where the token was stored only on the first profile are migrated on startup.

Quota usage, concurrent IP limits and speed throttling are enforced across the User's selected Inbounds as one account policy. Per-profile credentials remain distinct, but the subscription and account settings are shared.

The dashboard User card exposes one subscription URL, one account-level edit action and one delete action. Inbound membership is listed for reference, and additional fixed Inbounds may be attached to the User. The Groups page is hidden from the dashboard; legacy subscription-group records and API routes are retained for backward compatibility.

For Windows visual testing, use the isolated local Docker preview documented in [LOCAL_WINDOWS_PREVIEW.md](LOCAL_WINDOWS_PREVIEW.md). This does not deploy to Altare or modify production state.
