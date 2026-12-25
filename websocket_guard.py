"""Serialize writes to a public Starlette WebSocket and make close idempotent."""

import asyncio

from fastapi import WebSocketDisconnect


def _is_closed_websocket_error(exc: RuntimeError) -> bool:
    message = str(exc).lower()
    return (
        ("websocket.send" in message and "websocket.close" in message)
        or "once a close message has been sent" in message
        or ("after sending" in message and "websocket.close" in message)
    )


class ClientWebSocketGuard:
    """Prevent concurrent send/close operations on one client WebSocket."""

    def __init__(self, websocket):
        self._websocket = websocket
        self._lock = asyncio.Lock()
        self._closed = False

    async def send_bytes(self, payload: bytes) -> bool:
        async with self._lock:
            if self._closed:
                return False
            try:
                await self._websocket.send_bytes(payload)
                return True
            except WebSocketDisconnect:
                self._closed = True
                return False
            except RuntimeError as exc:
                if not _is_closed_websocket_error(exc):
                    raise
                self._closed = True
                return False

    async def close(self, code: int, reason: str) -> None:
        async with self._lock:
            if self._closed:
                return
            # Mark closed before awaiting ASGI, so no later sender can race it.
            self._closed = True
            try:
                await self._websocket.close(code=code, reason=reason)
            except WebSocketDisconnect:
                return
            except RuntimeError as exc:
                if not _is_closed_websocket_error(exc):
                    raise

    async def mark_closed(self) -> None:
        """Record a peer-initiated disconnect without sending another close."""
        async with self._lock:
            self._closed = True
