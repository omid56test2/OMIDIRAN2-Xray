"""Raw WebSocket bridge into an authenticated private Xray inbound.

The public path selects a panel user; the private Xray listener then parses the
native VLESS / VMess / Trojan protocol stream. No user-selected upstream host or
port is accepted from a client.
"""
from __future__ import annotations

import asyncio
import logging
import secrets
from datetime import datetime

import websockets
from fastapi import WebSocket, WebSocketDisconnect
from websockets.exceptions import ConnectionClosed

import main
from relay_vless import _check_and_account, check_and_use
from speed_limit import throttle
from websocket_guard import ClientWebSocketGuard

logger = logging.getLogger("OMIDIRAN_PANEL.XRAY_BRIDGE")
RELAY_CLOSE_CODE = 1011


def _client_ip(ws: WebSocket) -> str:
    return main.client_ip(ws)


async def websocket_tunnel_xray(
    ws: WebSocket,
    key: str,
    expected_family: str,
) -> None:
    """Bridge one public WebSocket connection to the user's assigned Xray listener."""
    await ws.accept()
    async with main.LINKS_LOCK:
        uid, found = main.find_link_by_key(key)
        link = dict(found) if found else None

    if not uid or not link or not main.is_link_allowed(link):
        await ws.close(code=1008, reason="not authorized")
        return

    protocol = main.normalize_protocol(link.get("protocol"))
    family, transport = main.split_protocol(protocol)
    if family != expected_family or transport != "ws":
        await ws.close(code=1008, reason="protocol / inbound mismatch")
        return

    manager = main.XRAY_MANAGER
    if manager is None or not manager.running:
        await ws.close(code=1011, reason="Xray runtime unavailable")
        return

    inbound_id = str(link.get("inbound_id") or "")
    try:
        upstream_url = manager.get_ws_url(inbound_id)
    except Exception:
        logger.warning(
            "No active Xray listener for user=%s inbound=%s",
            uid[:8], inbound_id[:12],
        )
        await ws.close(code=1008, reason="inbound unavailable")
        return

    ip = _client_ip(ws)
    if not main.is_ip_allowed(link, uid, ip):
        main.log_connection(uid, link.get("label", "?"), ip, rejected=True)
        await ws.close(code=1008, reason="ip limit reached")
        return

    conn_id = "xray-" + secrets.token_urlsafe(7)
    main.connections[conn_id] = {
        "uuid": uid,
        "ip": ip,
        "transport": f"{family}-ws-xray",
        "connected_at": datetime.now().isoformat(),
        "bytes": 0,
    }
    main.log_connection(uid, link.get("label", "?"), ip)
    client_ws = ClientWebSocketGuard(ws)

    async def account(payload: bytes, direction: str) -> bool:
        if family == "vless":
            accepted = await _check_and_account(uid, len(payload), direction)
            return accepted == len(payload)
        # VMess AEAD and Trojan framing must remain whole; do not truncate an
        # encrypted/authenticated WebSocket message at the quota boundary.
        return await check_and_use(uid, len(payload), direction)

    try:
        async with websockets.connect(
            upstream_url,
            open_timeout=8,
            close_timeout=5,
            ping_interval=20,
            ping_timeout=20,
            max_size=None,
            max_queue=32,
        ) as upstream:

            async def client_to_xray() -> None:
                while True:
                    message = await ws.receive()
                    if message.get("type") == "websocket.disconnect":
                        await client_ws.mark_closed()
                        return
                    payload = message.get("bytes")
                    if payload is None:
                        payload = (message.get("text") or "").encode("utf-8")
                    if not payload:
                        continue
                    if not await account(payload, "up"):
                        await client_ws.close(1008, "quota / user limit reached")
                        await upstream.close(code=1008, reason="quota / user limit reached")
                        return
                    await throttle(uid, len(payload))
                    main.stats["total_requests"] = int(main.stats.get("total_requests", 0) or 0) + 1
                    conn = main.connections.get(conn_id)
                    if conn is not None:
                        conn["bytes"] += len(payload)
                    await upstream.send(payload)

            async def xray_to_client() -> None:
                async for message in upstream:
                    payload = message if isinstance(message, bytes) else message.encode("utf-8")
                    if not payload:
                        continue
                    if not await account(payload, "down"):
                        await client_ws.close(1008, "quota / user limit reached")
                        await upstream.close(code=1008, reason="quota / user limit reached")
                        return
                    await throttle(uid, len(payload))
                    conn = main.connections.get(conn_id)
                    if conn is not None:
                        conn["bytes"] += len(payload)
                    if not await client_ws.send_bytes(payload):
                        await upstream.close()
                        return

            tasks = {
                asyncio.create_task(client_to_xray(), name=f"{family}-up-{conn_id}"),
                asyncio.create_task(xray_to_client(), name=f"{family}-down-{conn_id}"),
            }
            done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)

            for task in pending:
                task.cancel()
            await asyncio.gather(*pending, return_exceptions=True)
            for task in done:
                try:
                    task.result()
                except (WebSocketDisconnect, ConnectionClosed):
                    pass

    except WebSocketDisconnect:
        pass
    except (asyncio.TimeoutError, OSError, ConnectionClosed) as exc:
        main.stats["total_errors"] = int(main.stats.get("total_errors", 0) or 0) + 1
        logger.warning("%s Xray bridge unavailable: %s", family.upper(), type(exc).__name__)
        await client_ws.close(RELAY_CLOSE_CODE, "upstream unavailable")
    except asyncio.CancelledError:
        raise
    except Exception:
        main.stats["total_errors"] = int(main.stats.get("total_errors", 0) or 0) + 1
        logger.exception("Unexpected %s Xray bridge error", family.upper())
        await client_ws.close(RELAY_CLOSE_CODE, "upstream error")
    finally:
        main.connections.pop(conn_id, None)
        main.request_save()
