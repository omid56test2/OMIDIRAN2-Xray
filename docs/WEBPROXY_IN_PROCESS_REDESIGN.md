# Telegram Web Proxy: in-process relay

Status: implemented behind the experimental WEBPROXY_NATIVE_RELAY=1 switch; the default remains the known-good legacy Telegram relay. Native mode is not production-certified until real Telegram clients pass end-to-end testing.

## Goal

Assigning or revoking a user's Telegram Web Proxy must be a panel-state operation. It must not rewrite per-user MTProxy profiles and restart the Go relay and MTProxy processes. Each logical User receives one random personal Web Proxy secret. The relay authenticates that secret, attributes the actual relayed bytes to the same logical User as the Xray profiles, and applies the User's existing shared quota.

## Current Native data path

Telegram Web Proxy client -> HTTPS/WSS -> Nginx public gateway -> FastAPI application (bridge, session creation, WebSocket) -> in-process TWP session registry -> personal MTProxy handshake validation -> translation to a fresh handshake using one private backend secret -> local official MTProxy TCP listener -> Telegram DC.

Unlike SpiderPanel's direct-to-DC implementation, the current Native implementation retains the official MTProxy daemon as one shared private backend. It does not create one daemon per user. User-specific secrets terminate at the FastAPI relay; the relay translates each stream to a fixed private backend secret. This keeps assignment changes independent of the MTProxy process lifecycle while reusing the official MTProxy implementation for upstream Telegram connectivity.

## User assignment lifecycle

1. Assign: generate one cryptographically random 128-bit secret and persist it against the logical User ID. The t.me/webproxy link contains that user's secret-derived bridge capability.
2. Connect: resolve the capability to exactly one currently authorised user; mint a short-lived bootstrap token; create a session after validating the bootstrap and HELLO frame.
3. Attach carrier: open and attach the authenticated WebSocket before forwarding WELCOME to the Telegram client. The client must not start streams before the carrier is ready.
4. Stream: validate each user's MTProxy handshake, translate it to the private backend secret, and forward bounded streams with per-stream flow control.
5. Revoke / disable / delete: remove the assignment and drop all in-memory sessions for that User. Re-check current User authorisation at session creation, WebSocket upgrade, and while processing frames.
6. Persist: assignment changes save the panel state but do not rewrite runtime profile files or reload child processes in Native mode.

## Shared User quota and card display

Web Proxy consumption is deliberately not a separate allowance or counter.

- _native_twp_account reserves uplink and downlink bytes against logical_user_used_bytes and the existing limit_bytes.
- Accepted bytes are charged to the existing User profile's used_bytes counter. There is no webproxy_used_bytes field or independent Web Proxy quota.
- The existing /api/users response aggregates every profile's used_bytes into user_used_bytes; the Users card displays that shared total against the User's existing limit.
- Therefore 500 MB consumed through Xray plus 300 MB consumed through Web Proxy appears as 800 MB of the same User quota. The same quota prevents further traffic through either path when exhausted.
- Upload and download counters remain directional details on the existing profile; they do not create another quota.

## Runtime readiness scope

Native readiness checks verify that the signing key and private backend secret are available, the MTProxy stats API responds, and the local MTProxy TCP listener accepts a connection. The UI labels this state Backend ready and explains that it does not prove a Telegram client-to-DC session. End-to-end compatibility must be demonstrated by a real client test; a green local health check is not sufficient.

## Security and reliability

- Bind bridge capabilities and bootstrap/session tokens to the canonical configured hostname, never an arbitrary incoming Host header.
- Store the HMAC signing key atomically with restrictive file permissions; do not derive it from user secrets.
- Use constant-time comparisons for capabilities, MACs, and secret-dependent authentication checks.
- Never put a personal proxy secret, bootstrap token, or session token in access logs, error logs, activity logs, or ordinary user-list responses.
- Keep per-session and global buffers bounded. Reject malformed frame lengths, invalid stream IDs, invalid window updates, replayed/unknown control messages, and excessive open streams.
- Use one ASGI worker for the first rollout. The session registry is process-local; multi-worker or multi-replica operation requires sticky routing plus a shared session registry or explicit session-owner routing. A shared signing key alone is insufficient.
- Keep the legacy implementation and rollback switch until protocol and load tests pass. WEBPROXY_NATIVE_RELAY defaults to 0.

## Verification currently present

- Unit tests cover MTProxy secret decoding, handshake authentication, AES-CTR direction state, translated backend handshakes, frame parsing, capability and token validation.
- Fake-backend integration tests cover bidirectional byte forwarding, shared-quota charging, and quota exhaustion.
- Assignment tests assert that Native assignment does not request supervisor reloads and that revocation removes active sessions.
- Bridge regression tests assert that the WebSocket is attached before WELCOME is forwarded.
- CI builds the container, smoke-tests the unchanged legacy mode and the Native startup path, and publishes an immutable image.

These checks are not a substitute for real Telegram client tests. The CI Native smoke test does not launch Telegram Desktop or Telegram Android and does not prove end-to-end traffic through a real Telegram DC.

## Required before enabling Native in a live service

1. Test the generated personal link with the exact Telegram Desktop version intended for use.
2. Test the exact Telegram Android/WebView versions intended for use, including the injected TelegramWebProxy boundary. Treat iOS separately until verified.
3. Confirm browsing, upload and download traffic; verify that both directions increment the same User usage shown on the Users card.
4. Reach the User's quota through mixed Xray and Web Proxy traffic and confirm both paths stop at the same limit without overrun.
5. Unassign, disable, expire and delete a User while a session is open; verify that the session and all streams close immediately.
6. Test many concurrent streams, high throughput, slow clients and stalled backend sockets. Confirm memory stays within the configured budgets.
7. Test restart/redeploy behavior and persistent assignments on the actual Altare preview service.

Do not enable Native in Production until these checks pass. The currently published image is built with the default legacy mode; setting WEBPROXY_NATIVE_RELAY=1 is an explicit opt-in to the experimental path.