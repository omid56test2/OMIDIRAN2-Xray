# VLESS WebSocket ingress proxy.
#
# FastAPI keeps the public /ws/{uuid} endpoint and enforces panel policy.
# Xray Core receives the original VLESS stream over a private loopback WebSocket
# and performs protocol parsing, destination dialing, and data forwarding.

import asyncio
import logging
import os
import secrets
from datetime import datetime

import websockets
from fastapi import WebSocket, WebSocketDisconnect
from websockets.exceptions import ConnectionClosed

from main import (
    LINKS,
    LINKS_LOCK,
    stats,
    connections,
    logger,
    is_link_allowed,
    is_ip_allowed,
    request_save,
    log_connection,
)
from speed_limit import throttle
from quota_policy import quota_allowance
from websocket_guard import ClientWebSocketGuard
# Legacy protocol helpers remain public for VMess/XHTTP modules that reuse them.
from relay_vless_legacy import parse_vless_header

XRAY_ENABLED = os.environ.get("XRAY_ENABLED", "0").strip().lower() in {"1", "true", "yes", "on"}
XRAY_WS_URL = os.environ.get("XRAY_WS_URL", "ws://127.0.0.1:10001/vless")
RELAY_CLOSE_CODE = 1011


def _ws_client_ip(ws: WebSocket) -> str:
    forwarded = ws.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",", 1)[0].strip()
    real_ip = ws.headers.get("x-real-ip")
    if real_ip:
        return real_ip.strip()
    return ws.client.host if ws.client else "unknown"


async def _check_and_account(uid: str, amount: int, direction: str) -> int:
    # Check the remaining quota and account only the bytes that can be relayed.
    # The lock makes upload/download accounting atomic across simultaneous tasks.
    from main import LINKS_LOCK, LINKS, is_link_allowed, logical_user_used_bytes, stats, hourly_traffic, now_ir

    async with LINKS_LOCK:
        link = LINKS.get(uid)
        if not link or not is_link_allowed(link):
            return 0

        quota_link = dict(link)
        quota_link["used_bytes"] = logical_user_used_bytes(link)
        accepted = quota_allowance(quota_link, amount)
        if accepted <= 0:
            return 0

        link["used_bytes"] = int(link.get("used_bytes", 0) or 0) + accepted
        counter = "up_bytes" if direction == "up" else "down_bytes"
        link[counter] = int(link.get(counter, 0) or 0) + accepted
        stats["total_bytes"] = int(stats.get("total_bytes", 0) or 0) + accepted
        hour_key = now_ir().strftime("%H:00")
        hourly_traffic[hour_key] = int(hourly_traffic.get(hour_key, 0) or 0) + accepted
        return accepted


async def check_and_use(uid: str, amount: int, direction: str = "") -> bool:
    """Compatibility helper retained for VMess, which imports this function.

    VMess treats each frame as an indivisible encrypted record, so accept it
    only when the complete frame fits in the remaining quota.
    """
    from main import LINKS_LOCK, LINKS, is_link_allowed, logical_user_used_bytes, stats, hourly_traffic, now_ir

    async with LINKS_LOCK:
        link = LINKS.get(uid)
        if not link or not is_link_allowed(link):
            return False
        quota_link = dict(link)
        quota_link["used_bytes"] = logical_user_used_bytes(link)
        accepted = quota_allowance(quota_link, amount)
        if accepted != amount:
            return False

        link["used_bytes"] = int(link.get("used_bytes", 0) or 0) + accepted
        if direction == "up":
            link["up_bytes"] = int(link.get("up_bytes", 0) or 0) + accepted
        elif direction == "down":
            link["down_bytes"] = int(link.get("down_bytes", 0) or 0) + accepted
        stats["total_bytes"] = int(stats.get("total_bytes", 0) or 0) + accepted
        hour_key = now_ir().strftime("%H:00")
        hourly_traffic[hour_key] = int(hourly_traffic.get(hour_key, 0) or 0) + accepted
        return True


async def websocket_tunnel(ws: WebSocket, uuid: str):
    # Backward-compatible local development mode. Production Docker enables
    # Xray explicitly and fails startup if the core cannot be started.
    if not XRAY_ENABLED:
        from relay_vless_legacy import websocket_tunnel as legacy_tunnel
        await legacy_tunnel(ws, uuid)
        return

    await ws.accept()

    async with LINKS_LOCK:
        link = dict(LINKS.get(uuid) or {})

    if not link or not is_link_allowed(link):
        logger.debug("VLESS WS rejected: inactive, expired, over quota, or unknown UUID")
        await ws.close(code=1008, reason="not authorized")
        return

    ip = _ws_client_ip(ws)
    if not is_ip_allowed(link, uuid, ip):
        log_connection(uuid, link.get("label", "?"), ip, rejected=True)
        await ws.close(code=1008, reason="ip limit reached")
        return

    conn_id = secrets.token_urlsafe(6)
    connections[conn_id] = {
        "uuid": uuid,
        "ip": ip,
        "transport": "vless-ws-xray",
        "connected_at": datetime.now().isoformat(),
        "bytes": 0,
    }
    log_connection(uuid, link.get("label", "?"), ip)
    client_ws = ClientWebSocketGuard(ws)

    upstream = None
    try:
        # Each user is pinned to the private listener for its selected
        # Inbound. The public /ws/{uuid} path is never forwarded to Xray.
        from main import XRAY_MANAGER
        upstream_url = (
            XRAY_MANAGER.get_ws_url(link.get("inbound_id"))
            if XRAY_MANAGER is not None and XRAY_MANAGER.running
            else XRAY_WS_URL
        )
        async with websockets.connect(
            upstream_url,
            open_timeout=8,
            close_timeout=5,
            ping_interval=20,
            ping_timeout=20,
            max_size=None,
            max_queue=32,
        ) as upstream:

            async def client_to_xray():
                while True:
                    try:
                        message = await ws.receive()
                    except WebSocketDisconnect:
                        await client_ws.mark_closed()
                        return
                    if message.get("type") == "websocket.disconnect":
                        await client_ws.mark_closed()
                        return
                    payload = message.get("bytes")
                    if payload is None:
                        payload = (message.get("text") or "").encode("utf-8")
                    if not payload:
                        continue

                    original_size = len(payload)
                    accepted = await _check_and_account(uuid, original_size, "up")
                    if accepted <= 0:
                        await client_ws.close(code=1008, reason="quota/disabled")
                        await upstream.close(code=1008, reason="quota/disabled")
                        return

                    payload = payload[:accepted]
                    await throttle(uuid, accepted)
                    stats["total_requests"] = int(stats.get("total_requests", 0) or 0) + 1
                    if conn_id in connections:
                        connections[conn_id]["bytes"] += accepted
                    await upstream.send(payload)

                    if accepted < original_size:
                        await client_ws.close(code=1008, reason="quota reached")
                        await upstream.close(code=1008, reason="quota reached")
                        return

            async def xray_to_client():
                async for message in upstream:
                    payload = message if isinstance(message, bytes) else message.encode("utf-8")
                    if not payload:
                        continue

                    original_size = len(payload)
                    accepted = await _check_and_account(uuid, original_size, "down")
                    if accepted <= 0:
                        await client_ws.close(code=1008, reason="quota/disabled")
                        await upstream.close(code=1008, reason="quota/disabled")
                        return

                    payload = payload[:accepted]
                    await throttle(uuid, accepted)
                    if conn_id in connections:
                        connections[conn_id]["bytes"] += accepted
                    if not await client_ws.send_bytes(payload):
                        await upstream.close()
                        return

                    if accepted < original_size:
                        await client_ws.close(code=1008, reason="quota reached")
                        await upstream.close(code=1008, reason="quota reached")
                        return

            tasks = {
                asyncio.create_task(client_to_xray(), name=f"vless-up-{conn_id}"),
                asyncio.create_task(xray_to_client(), name=f"vless-down-{conn_id}"),
            }
            done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)

            for task in pending:
                task.cancel()
            for task in pending:
                try:
                    await task
                except asyncio.CancelledError:
                    pass
                except Exception:
                    pass
            for task in done:
                try:
                    task.result()
                except (WebSocketDisconnect, ConnectionClosed):
                    pass

    except WebSocketDisconnect:
        pass
    except (asyncio.TimeoutError, OSError, ConnectionClosed) as exc:
        stats["total_errors"] = int(stats.get("total_errors", 0) or 0) + 1
        logger.warning("VLESS/Xray bridge unavailable: %s", type(exc).__name__)
        await client_ws.close(code=RELAY_CLOSE_CODE, reason="upstream unavailable")
    except Exception:
        stats["total_errors"] = int(stats.get("total_errors", 0) or 0) + 1
        logger.exception("Unexpected VLESS/Xray bridge error")
        await client_ws.close(code=RELAY_CLOSE_CODE, reason="upstream error")
    finally:
        connections.pop(conn_id, None)
        request_save()
