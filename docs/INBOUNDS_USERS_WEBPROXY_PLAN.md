# OMIDIRAN2 Inbounds, Users, and Telegram WEB Proxy Plan

Branch: `feature/inbounds-users-webproxy`  
Base: `xray-migration`

## Current branch implementation status

- Persistent `inbounds` state and deterministic migration are implemented. Existing user UUIDs, Trojan passwords, subscription tokens, quotas, expiry dates and traffic counters are preserved.
- The panel has separate Inbounds and Users sections and authenticated `/api/inbounds` and `/api/users` APIs. New Inbounds are restricted to four protocol choices: VLESS, VMess, Trojan and Shadowsocks, all over WebSocket. Existing XHTTP records remain readable for backwards compatibility but are no longer selectable for new Inbounds. Legacy `/api/links` and public subscription paths remain available.
- For VLESS/VMess/Trojan WebSocket profiles, Xray Core dynamically creates private loopback listeners and reconciles each user's access using HandlerService. Shadowsocks uses classic AEAD (`aes-256-gcm`) with per-user credentials and is being validated separately; do not enable it for production until its client-to-echo smoke test passes.
- Shadowsocks users receive SIP002 links with explicit `v2ray-plugin` options (`mode=websocket`, public `host`, `/ws/shadowsocks/{user-id}` `path`, `tls`, and `mux=0`) so compatible clients such as v2rayN can import the transport settings. The panel exposes that exact WebSocket route and keeps `/shadowsocks/{user-id}` as a legacy alias. New listeners do not move existing listener ports.
- All public profiles still use the current Altare HTTPS/443 ingress. The port shown in an Inbound profile is the shared public edge port, not the private Xray listener port.
- Legacy XHTTP remains on the existing Python adapter. HTTPUpgrade and Telegram WEB are not enabled or advertised as supported.
- This is still a draft feature branch. Nothing has been merged to `xray-migration`, no release image has been published from this branch, and no Altare service or `/data` volume has been changed.
## Product goals

1. Replace the visible **Configurations** section with **Inbounds**.
2. Add a separate **Users** section. A user belongs to exactly one inbound and keeps per-user quota, expiry, IP limit, speed limit, activation, traffic counters, link/QR sharing, and usage reset.
3. Keep the current Neon Arena / Daylight HUD visual system unchanged. New screens must reuse existing dashboard classes, theme variables, responsive patterns, language toggles, and current `gaming_skin.py` injection. Do not redesign or replace the current CSS/theme layers.
4. Add Telegram's actual **WEB proxy** type as a dedicated relay feature, not as a renamed generic HTTP proxy.

## Existing implementation facts

- Existing persistent state is `/data/gateway_state.json`, with `links` and `subs`.
- Existing records in `LINKS` already hold user-like fields: UUID, label, active state, quota, expiry, IP limit, speed limit, traffic counters, protocol and link material.
- Existing user records are consumed by subscriptions, groups, public pages, the Telegram bot, relay handlers and usage accounting. They must not be renamed or discarded in a breaking migration.
- The current UI offers nine combinations: VLESS/VMess/Trojan over WebSocket, XHTTP packet-up and XHTTP stream-up.
- The feature branch now provisions one private loopback Xray WebSocket inbound per enabled VLESS/VMess/Trojan profile. VLESS, VMess and Trojan WebSocket clients are bridged to the assigned native Xray listener. XHTTP packet-up/stream-up remain on the existing Python adapter.
- The current `/proxy/{target_url:path}` route is a generic HTTP forwarder, not Telegram WEB proxy. It must not be exposed as a public unrestricted proxy.
- Docker still exposes only the management web app port (8000). Xray API and per-profile WS listeners bind to loopback; the old VLESS WS listener retains `127.0.0.1:10001/vless` for compatibility. The Altare public ingress remains the shared HTTPS/443 edge.

## Data model and backward compatibility

- Add a persistent `inbounds` collection. Each inbound has a stable ID/tag, display remark, proxy protocol, transport method, transport security, public port/host, transport-specific settings, enabled state and timestamps.
- Keep `LINKS` as the compatibility store for now; expose it as **Users** in the product/API layer. Add `inbound_id` to each user record.
- Existing records are migrated into automatically-created legacy inbound profiles grouped by compatible protocol, transport and listener settings. Keep UUIDs, passwords, links, groups, quotas, expiry dates, counters and all current data unchanged.
- Existing `/api/links`, subscription URLs, public pages and Telegram bot helpers remain supported while new `/api/inbounds` and `/api/users` interfaces are introduced.
- Never delete or regenerate a user's UUID, Trojan password, subscription token or traffic history during migration.

## Inbound editor

The Inbound editor should offer the currently implemented protocol/transport families and add HTTPUpgrade only after the public ingress/runtime can actually carry it. Store transport and security as separate fields. Validate protocol/transport/security combinations before writing state or generating share links.

For HTTPUpgrade, Xray documents one transport method with `path`, `host`, `headers` and inbound-only `acceptProxyProtocol`. The security layer is separate: `none` and `tls` are compatible; `reality` is not supported with HTTPUpgrade. Therefore the UI must not present REALITY as a valid HTTPUpgrade option. See:
- https://xtls.github.io/en/config/transports/httpupgrade.html
- https://xtls.github.io/en/config/transport.html

The current Altare ingress terminates public HTTPS and forwards to the web app. Before enabling HTTPUpgrade, verify whether Altare can pass the required HTTP/1.1 Upgrade to a dedicated backend listener or whether a different listener/reverse-proxy arrangement is required. A UI-only HTTPUpgrade option is not acceptable.

## Users screen

- Add User modal: inbound selector, optional email/name (empty means a generated unique name), and the existing quota/expiry/IP-limit/speed-limit controls.
- User cards/table: inbound, identity, enabled/disabled, expiry, used/remaining traffic, IP sessions/limit, speed limit and active connections.
- Actions: edit, enable/disable, reset usage, copy link, copy subscription, QR, revoke/delete.
- Validate unique generated emails within the selected inbound. Never allow a user to be silently assigned to an incompatible inbound.
- Users should inherit protocol and transport from the inbound; the UI must not create a contradictory per-user protocol.

## Telegram WEB proxy

Telegram WEB is a distinct MTProxy carrier. The reference server protocol uses a Telegram-side WebView transport, a same-origin HTTPS/WebSocket carrier, multiplexed logical streams and a relay to a stock MTProxy. It is not equivalent to ordinary HTTP CONNECT, SOCKS5, or the existing `/proxy/{target_url}` endpoint.

Reference implementation and protocol:
- https://github.com/telegramdesktop/tproxy-server
- https://github.com/telegramdesktop/tproxy-server/blob/master/PROTOCOL.md

Before enabling it in the panel, verify hosting constraints: public TLS hostname, trusted TLS termination, route handling for the bridge and carrier endpoints, a private stock MTProxy backend, bounded relay/session resources, and secret-safe link generation. Do not accept a client-selected upstream host; the relay must use a configured private backend. Do not expose the backend MTProxy port publicly.

## UI preservation rules

- Preserve existing HTML theme tokens, dashboard CSS, logo, fonts, language handling, light/dark modes, mobile behavior, and both skin injectors.
- Reuse existing `topbar`, `card`, `create-panel`, `cfg-card`, `modal-v2`, buttons, badges, and spacing patterns.
- UI work should be additive: new sections, cards and JS functions; no wholesale CSS replacement and no visual-layer refactor.
- Keep stable IDs or provide compatibility aliases for existing JavaScript loaders and timers.

## Implementation sequence and acceptance gates

1. **State/API compatibility:** inbound data model, deterministic migration for existing links, authenticated inbound CRUD, user API facade, unit tests. Verify the old state can load and save without changing any existing user/link data.
2. **Panel UI:** Inbounds list/create/details and separate Users list/create/edit/actions. Reuse current skin. Verify RTL/LTR, dark/light and mobile layouts.
3. **Runtime integration:** VLESS/VMess/Trojan WebSocket multi-inbound routing and HandlerService user reconciliation are implemented in this branch. CI exercises VLESS and dynamic VMess/Trojan traffic through real Xray clients; quota/expiry/IP-limit/speed-limit/reconnect regression coverage remains a release gate.
4. **HTTPUpgrade:** not yet implemented. Enable only after the actual Altare ingress can pass the required HTTP/1.1 Upgrade bytes to a dedicated backend listener. A standard FastAPI WebSocket endpoint is not a substitute for a raw HTTPUpgrade stream.
5. **Telegram WEB:** not yet implemented. It needs a same-origin HTTPS/WebSocket bridge, bounded multiplexed sessions, and a private stock MTProxy backend. The upstream `telegramdesktop/tproxy-server` repository had no declared license in the reviewed GitHub metadata; do not vendor its source until licensing and hosting requirements are reviewed.
6. **Release:** full CI, Docker build and staging smoke tests. Production Altare app and its `/data` volume are not changed by this feature branch.

## Non-goals

- No production deployment from this branch.
- No removal of legacy endpoints or state keys in the first release.
- No visual redesign.
- No claim that a transport is supported until the actual listener/relay and its client handshake are tested.
