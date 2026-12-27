# Telegram Web Proxy: in-process relay redesign

Status: architecture target / not enabled in the current runtime.

## Why this redesign

The current implementation writes per-user secrets to `profiles.json`, then asks the container supervisor to stop and start both the Go relay and the stock MTProxy backend. That ties a user assignment operation to two child-process lifecycles. The dashboard can be kept online by Nginx routing, but the operation still waits for profile application and live relay sessions can be interrupted.

The target is to make assigning or removing a Web Proxy user a panel-state operation, not a process-reconfiguration operation.

## Target request and data flow

```text
Telegram Web Proxy client
  HTTPS / WSS on the canonical public hostname
             |
             v
       Nginx public gateway
             |
             v
       FastAPI application
       GET /?bridge=<capability>
       POST /api/v1/session
       WS   /api/v1/ws
             |
             v
     in-process TWP session registry
             |
     per-stream MTProxy handshake validation
     using the assigned user's own secret
             |
             v
       Telegram DC TCP/443
```

The relay validates the first 64-byte MTProxy handshake using the assigned user's 16-byte secret, derives independent AES-CTR stream state for both directions, creates a fresh Telegram-side handshake, and forwards encrypted stream data directly to the selected Telegram DC. No stock MTProxy daemon is needed in this data path.

## User assignment lifecycle

1. **Assign:** generate one cryptographically random 128-bit secret, persist it with the user assignment, and make the personal link available. No relay profile file is rewritten and no process is restarted.
2. **Connect:** resolve the bridge capability to exactly one currently authorised user; mint a short-lived bootstrap token; create a session only after verifying the bootstrap and HELLO frame.
3. **Stream:** bind the WebSocket session to the user ID and secret snapshot. Enforce bounded stream counts, bounded queues, flow-control windows, connection timeouts, and a single serialized sender per session.
4. **Revoke / disable / expire:** remove the assignment and terminate every in-memory session belonging to that user. Re-check user authorisation at session creation, WebSocket upgrade, and while processing frames.
5. **Account:** attribute uplink/downlink bytes to the logical user. Batch/coalesce state persistence; never write the complete user-state JSON for every frame.

## Security and reliability requirements

- Use the canonical configured hostname, never an arbitrary incoming `Host`, to bind bridge capabilities and session tokens.
- Store the HMAC signing key atomically with restrictive file permissions; do not derive it from user secrets.
- Use constant-time comparisons for capabilities, MACs, and secret-dependent authentication checks.
- Never put a personal proxy secret, bootstrap token, or session token in access logs, error logs, activity logs, or ordinary user-list responses.
- Keep all per-session and global buffers bounded. Reject malformed frame lengths, invalid stream IDs, invalid window updates, replayed/unknown control messages, and excessive open streams.
- Close a user's sessions immediately on unassignment, disable, expiry, quota exhaustion, or deletion.
- Do not silently advertise per-user quotas until Web Proxy byte accounting is actually enforced on the relay path.
- The initial in-memory registry is process-local. Run one FastAPI worker for the first rollout. Multi-worker or multi-replica operation requires sticky routing plus a shared session registry or an explicit session-owner routing design; a shared signing key alone is not sufficient.
- Keep the legacy implementation available behind a rollback switch until protocol and load tests pass.

## Required verification before enabling

1. Unit vectors for client handshake validation, AES-CTR direction state, Telegram-side handshake construction, capability derivation, and token validation.
2. Frame parser and session tests for malformed frames, duplicate stream IDs, flow-control windows, cancellation, queue caps, timeouts, and clean shutdown.
3. Fake-DC integration tests proving byte-for-byte bidirectional forwarding and correct byte accounting.
4. Revocation tests proving that an already-open session is closed immediately when the user is unassigned, disabled, expired, deleted, or exhausts quota.
5. A create/edit/unassign regression test proving that the FastAPI process and public listener remain alive and no supervisor reload is requested.
6. Real-client compatibility checks for the exact Telegram Desktop and Android versions intended for release. iOS must be treated separately until verified.
7. Load tests with many concurrent streams, high throughput, slow clients, and deliberately stalled DC sockets. Confirm memory stays within the configured budgets.

## Current implementation boundary

The current branch still uses the official Go `tproxy-server` relay and the stock MTProxy backend, with `profiles.json` plus supervisor reload on assignment changes. This document describes the intended replacement architecture; it does not claim that the new in-process relay is already implemented or active. Do not remove the legacy binaries, ports, profile handling, or rollback path until the native relay passes the verification above.
