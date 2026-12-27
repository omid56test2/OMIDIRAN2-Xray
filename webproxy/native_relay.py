"""Native Telegram Web Proxy relay.

The application owns the HTTPS bridge, bootstrap/session authorization, WebSocket
carrier and per-stream MTProxy secret translation. A single private MTProxy
backend secret is used for every upstream stream, so user assignment never
changes backend command-line arguments and never restarts either process.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import struct
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Awaitable, Callable, Optional

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

logger = logging.getLogger("OMIDIRAN_NATIVE_TWP")

# Shared-frame protocol v1.
FRAME_OPEN = 0x01
FRAME_DATA = 0x02
FRAME_CLOSE = 0x03
FRAME_WINDOW = 0x04
FRAME_PING = 0x05
FRAME_PONG = 0x06
FRAME_HELLO = 0x10
FRAME_WELCOME = 0x11
FRAME_BYE = 0x1F

HEADER_SIZE = 8
MAX_FRAME_PAYLOAD = 1024 * 1024
MAX_BATCH_FRAMES = 4096
MAX_WS_MESSAGE = 2 * 1024 * 1024
DATA_CHUNK = 64 * 1024
INITIAL_WINDOW = 4 * 1024 * 1024
MAX_STREAMS_PER_SESSION = 64
MAX_PENDING_PER_STREAM = 8 * 1024 * 1024
MAX_PENDING_PER_SESSION = 32 * 1024 * 1024
MAX_PENDING_ITEMS_PER_STREAM = 4096
MAX_PENDING_ITEMS_PER_SESSION = 16384
MAX_PENDING_BYTES_GLOBAL = 128 * 1024 * 1024
MAX_PENDING_ITEMS_GLOBAL = 65536
SESSION_TTL_SECONDS = 300
MAX_LIVE_SESSIONS = 512
MAX_SESSIONS_PER_USER = 8
HANDSHAKE_TIMEOUT_SECONDS = 15
BACKEND_CONNECT_TIMEOUT_SECONDS = 8
BACKEND_WRITE_TIMEOUT_SECONDS = 30
MAX_CLOSED_STREAM_IDS = 4096

WELCOME_FRAME = bytes((FRAME_WELCOME, 0, 0, 0, 0, 0, 0, 0))
HELLO_FRAME = bytes((FRAME_HELLO, 0, 0, 0, 0, 0, 0, 1, 1))
MT_PROXY_TAGS = {0xEFEFEFEF, 0xEEEEEEEE, 0xDDDDDDDD}
VALID_DC_IDS = {1, 2, 3, 4, 5}
TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{43}$")
CAPABILITY_RE = re.compile(r"^[A-Za-z0-9_-]{43}$")
SECRET_RE = re.compile(r"^(?:[0-9a-f]{32}|dd[0-9a-f]{32})$")

BytesCallback = Callable[[str, int, int, str, bool], Awaitable[int]]
ThrottleCallback = Callable[[str, int], Awaitable[None]]
SendCallback = Callable[[bytes], Awaitable[None]]


class RelayProtocolError(ValueError):
    """Raised when an authenticated client sends an invalid shared-frame batch."""


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def b64url_decode(value: str) -> bytes:
    text = str(value or "")
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def constant_time_equal(left: bytes | str, right: bytes | str) -> bool:
    if isinstance(left, str):
        left = left.encode("utf-8")
    if isinstance(right, str):
        right = right.encode("utf-8")
    return hmac.compare_digest(left, right)


def decode_proxy_secret(value: str | bytes) -> bytes:
    raw = value.decode("ascii") if isinstance(value, bytes) else str(value or "")
    raw = raw.strip().lower()
    if not SECRET_RE.fullmatch(raw):
        raise ValueError("invalid Telegram Web Proxy secret")
    if raw.startswith("dd"):
        raw = raw[2:]
    secret = bytes.fromhex(raw)
    if len(secret) != 16:
        raise ValueError("Telegram Web Proxy secret must decode to 16 bytes")
    return secret


class AesCtr:
    """Stateful AES-256-CTR stream; CTR encryption and decryption are identical."""

    __slots__ = ("_context",)

    def __init__(self, key: bytes, iv: bytes):
        if len(key) != 32 or len(iv) != 16:
            raise ValueError("invalid AES-CTR key or IV length")
        self._context = Cipher(algorithms.AES(key), modes.CTR(iv)).encryptor()

    def update(self, payload: bytes) -> bytes:
        return self._context.update(payload) if payload else b""


def _sha256(data: bytes) -> bytes:
    return hashlib.sha256(data).digest()


@dataclass
class ClientCrypto:
    dc_tag: int
    dc_id: int
    inbound: AesCtr
    outbound: AesCtr


@dataclass
class BackendCrypto:
    handshake: bytes
    inbound: AesCtr
    outbound: AesCtr


def decode_client_handshake(packet: bytes, user_secret: bytes) -> ClientCrypto:
    """Authenticate and consume the 64-byte client-side MTProxy obfuscated hello."""
    if len(packet) != 64:
        raise ValueError("MTProxy handshake must be exactly 64 bytes")
    if len(user_secret) != 16:
        raise ValueError("invalid user secret length")

    material = packet[8:56]
    reverse_material = material[::-1]
    client_in = AesCtr(_sha256(material[:32] + user_secret), material[32:48])
    client_out = AesCtr(_sha256(reverse_material[:32] + user_secret), reverse_material[32:48])
    clear = client_in.update(packet)

    dc_tag = struct.unpack("<I", clear[56:60])[0]
    dc_id = struct.unpack("<h", clear[60:62])[0]
    if dc_tag not in MT_PROXY_TAGS or abs(dc_id) not in VALID_DC_IDS:
        raise ValueError("invalid MTProxy handshake tag or datacenter")
    if clear[62] != 0 or clear[63] != 0:
        raise ValueError("invalid MTProxy handshake reserved bytes")
    return ClientCrypto(dc_tag=dc_tag, dc_id=dc_id, inbound=client_in, outbound=client_out)


def _looks_like_reserved_nonce(value: bytes) -> bool:
    if value[0] == 0xEF:
        return True
    first = struct.unpack("<I", value[:4])[0]
    second = struct.unpack("<I", value[4:8])[0]
    return first in {
        0x44414548, 0x54534F50, 0x20544547,
        0xEEEEEEEE, 0xDDDDDDDD,
    } or second == 0


def create_backend_handshake(dc_tag: int, dc_id: int, backend_secret: bytes) -> BackendCrypto:
    """Create a fresh MTProxy hello encrypted for the one private backend secret."""
    if len(backend_secret) != 16:
        raise ValueError("invalid backend secret length")

    nonce = bytearray(64)
    for _ in range(32):
        candidate = secrets.token_bytes(64)
        if not _looks_like_reserved_nonce(candidate):
            nonce[:] = candidate
            break
    else:
        raise RuntimeError("could not generate a valid MTProxy nonce")

    struct.pack_into("<I", nonce, 56, dc_tag)
    struct.pack_into("<h", nonce, 60, dc_id)
    nonce[62] = 0
    nonce[63] = 0

    material = bytes(nonce[8:56])
    reverse_material = material[::-1]

    backend_out = AesCtr(_sha256(material[:32] + backend_secret), material[32:48])
    backend_in = AesCtr(_sha256(reverse_material[:32] + backend_secret), reverse_material[32:48])
    encrypted = backend_out.update(bytes(nonce))
    wire = bytes(nonce[:56]) + encrypted[56:64]
    return BackendCrypto(handshake=wire, inbound=backend_in, outbound=backend_out)


def encode_frame(frame_type: int, stream_id: int, payload: bytes = b"") -> bytes:
    if not 0 <= stream_id <= 0xFFFFFF:
        raise ValueError("stream id out of range")
    if len(payload) > MAX_FRAME_PAYLOAD:
        raise ValueError("frame payload too large")
    first = ((frame_type & 0xFF) << 24) | stream_id
    return struct.pack(">II", first, len(payload)) + payload


def parse_frames(batch: bytes) -> list[tuple[int, int, bytes]]:
    if not batch or len(batch) > MAX_WS_MESSAGE:
        raise RelayProtocolError("invalid WebSocket message size")
    result: list[tuple[int, int, bytes]] = []
    offset = 0
    while offset < len(batch):
        if len(result) >= MAX_BATCH_FRAMES or len(batch) - offset < HEADER_SIZE:
            raise RelayProtocolError("malformed shared-frame batch")
        first, length = struct.unpack_from(">II", batch, offset)
        if length > MAX_FRAME_PAYLOAD or offset + HEADER_SIZE + length > len(batch):
            raise RelayProtocolError("invalid shared-frame payload length")
        frame_type = (first >> 24) & 0xFF
        stream_id = first & 0xFFFFFF
        payload = batch[offset + HEADER_SIZE:offset + HEADER_SIZE + length]
        result.append((frame_type, stream_id, payload))
        offset += HEADER_SIZE + length
    return result


def is_hello_frame(batch: bytes) -> bool:
    try:
        frames = parse_frames(batch)
    except RelayProtocolError:
        return False
    return frames == [(FRAME_HELLO, 0, b"\x01")]


def compute_bridge_capability(secret: bytes, host: str) -> str:
    message = b"tdesktop-web-proxy-bridge-v1\n" + str(host).lower().encode("ascii")
    return b64url(hmac.new(secret, message, hashlib.sha256).digest())


def capability_matches(candidate: str, secret: bytes, host: str) -> bool:
    if not CAPABILITY_RE.fullmatch(str(candidate or "")):
        return False
    expected = compute_bridge_capability(secret, host)
    return constant_time_equal(candidate, expected)


def create_bootstrap_token(signing_key: bytes, user_id: str, host: str, ttl: int = 120) -> str:
    payload = {
        "u": str(user_id),
        "h": str(host).lower(),
        "exp": int(time.time()) + max(30, min(int(ttl), 300)),
        "n": b64url(secrets.token_bytes(16)),
    }
    encoded = b64url(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    signature = hmac.new(signing_key, b"omidiran-twp-bootstrap-v1\n" + encoded.encode("ascii"), hashlib.sha256).digest()
    return encoded + "." + b64url(signature)


def verify_bootstrap_token(signing_key: bytes, token: str, host: str) -> tuple[str, str] | None:
    if not token or token.count(".") != 1:
        return None
    encoded, signature = token.split(".", 1)
    if not encoded or not signature:
        return None
    expected = hmac.new(signing_key, b"omidiran-twp-bootstrap-v1\n" + encoded.encode("ascii"), hashlib.sha256).digest()
    try:
        supplied = b64url_decode(signature)
        payload = json.loads(b64url_decode(encoded).decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    if not constant_time_equal(supplied, expected) or not isinstance(payload, dict):
        return None
    if payload.get("h") != str(host).lower():
        return None
    try:
        expires = int(payload.get("exp", 0))
    except (TypeError, ValueError):
        return None
    nonce = str(payload.get("n") or "")
    user_id = str(payload.get("u") or "")
    if expires < int(time.time()) or not user_id or not re.fullmatch(r"[A-Za-z0-9_-]{20,64}", nonce):
        return None
    return user_id, nonce


def create_session_token(signing_key: bytes, host: str) -> str:
    nonce = secrets.token_bytes(16)
    mac = hmac.new(
        signing_key,
        b"omidiran-twp-session-v1\n" + str(host).lower().encode("ascii") + b"\n" + nonce,
        hashlib.sha256,
    ).digest()
    return b64url(nonce + mac[:16])


def verify_session_token(signing_key: bytes, host: str, token: str) -> bool:
    if not TOKEN_RE.fullmatch(str(token or "")):
        return False
    try:
        raw = b64url_decode(token)
    except (ValueError, TypeError):
        return False
    if len(raw) != 32 or b64url(raw) != token:
        return False
    expected = hmac.new(
        signing_key,
        b"omidiran-twp-session-v1\n" + str(host).lower().encode("ascii") + b"\n" + raw[:16],
        hashlib.sha256,
    ).digest()
    return constant_time_equal(raw[16:], expected[:16])


@dataclass
class StreamState:
    stream_id: int
    receive_window: int = INITIAL_WINDOW
    send_credit: int = INITIAL_WINDOW
    handshake: bytearray = field(default_factory=bytearray)
    queue: deque[bytes] = field(default_factory=deque)
    queued_bytes: int = 0
    writer: asyncio.StreamWriter | None = None
    reader: asyncio.StreamReader | None = None
    client_crypto: ClientCrypto | None = None
    backend_crypto: BackendCrypto | None = None
    drain_event: asyncio.Event = field(default_factory=asyncio.Event)
    window_event: asyncio.Event = field(default_factory=asyncio.Event)
    drain_task: asyncio.Task | None = None
    reader_task: asyncio.Task | None = None
    handshake_task: asyncio.Task | None = None
    closed: bool = False


class RelaySession:
    """One authenticated carrier session multiplexing multiple MTProxy streams."""

    def __init__(
        self,
        token: str,
        user_id: str,
        user_secret: bytes,
        backend_secret: bytes,
        backend_host: str,
        backend_port: int,
        *,
        on_bytes: Optional[BytesCallback] = None,
        is_authorized: Optional[Callable[[str], bool]] = None,
        on_throttle: Optional[ThrottleCallback] = None,
        reserve_pending: Optional[Callable[[int, int], bool]] = None,
        release_pending: Optional[Callable[[int, int], None]] = None,
    ):
        self.token = token
        self.user_id = str(user_id)
        self.user_secret = user_secret
        self.backend_secret = backend_secret
        self.backend_host = backend_host
        self.backend_port = int(backend_port)
        self.on_bytes = on_bytes
        self.is_authorized = is_authorized
        self.on_throttle = on_throttle
        self._reserve_pending = reserve_pending
        self._release_pending = release_pending
        self.created_at = time.time()
        self.last_activity = self.created_at
        self.expires_at = self.created_at + SESSION_TTL_SECONDS
        self.closed = False
        self.closed_event = asyncio.Event()
        self.streams: dict[int, StreamState] = {}
        self.closed_ids: deque[int] = deque(maxlen=MAX_CLOSED_STREAM_IDS)
        self._closed_id_set: set[int] = set()
        self._send: SendCallback | None = None
        self._send_lock = asyncio.Lock()
        self._attached = False
        self._pending_session_bytes = 0
        self._pending_session_items = 0

    def touch(self) -> None:
        now = time.time()
        self.last_activity = now
        self.expires_at = now + SESSION_TTL_SECONDS

    async def attach(self, sender: SendCallback) -> bool:
        if self.closed or self._attached:
            return False
        self._send = sender
        self._attached = True
        return True

    async def on_ws_message(self, batch: bytes) -> None:
        if self.closed:
            return
        self.touch()
        if self.is_authorized is not None and not self.is_authorized(self.user_id):
            await self.shutdown("authorization_revoked")
            return
        try:
            frames = parse_frames(batch)
        except RelayProtocolError:
            await self.shutdown("invalid_frame_batch")
            return

        for frame_type, stream_id, payload in frames:
            if self.closed:
                return
            if stream_id == 0:
                if frame_type == FRAME_PONG and len(payload) <= 64:
                    continue
                await self.shutdown("invalid_control_frame")
                return

            if frame_type == FRAME_OPEN:
                if payload or stream_id in self.streams or stream_id in self._closed_id_set:
                    await self.shutdown("invalid_stream_open")
                    return
                if len(self.streams) >= MAX_STREAMS_PER_SESSION:
                    await self._emit(FRAME_CLOSE, stream_id)
                    self._remember_closed(stream_id)
                    continue
                stream = StreamState(stream_id=stream_id)
                self.streams[stream_id] = stream
                stream.drain_task = asyncio.create_task(self._drain_uplink(stream))
                stream.handshake_task = asyncio.create_task(self._expire_uninitialised_stream(stream))
                continue

            stream = self.streams.get(stream_id)
            if frame_type == FRAME_DATA:
                if stream is None:
                    if stream_id in self._closed_id_set:
                        continue
                    await self.shutdown("data_for_unknown_stream")
                    return
                if not payload or len(payload) > stream.receive_window:
                    await self._close_stream(stream_id, notify=True)
                    continue
                if (
                    stream.queued_bytes + len(payload) > MAX_PENDING_PER_STREAM
                    or self._pending_session_bytes + len(payload) > MAX_PENDING_PER_SESSION
                    or len(stream.queue) >= MAX_PENDING_ITEMS_PER_STREAM
                    or self._pending_session_items >= MAX_PENDING_ITEMS_PER_SESSION
                ):
                    await self._close_stream(stream_id, notify=True)
                    continue
                if self._reserve_pending is not None and not self._reserve_pending(len(payload), 1):
                    await self._close_stream(stream_id, notify=True)
                    continue
                stream.receive_window -= len(payload)
                stream.queue.append(bytes(payload))
                stream.queued_bytes += len(payload)
                self._pending_session_bytes += len(payload)
                self._pending_session_items += 1
                stream.drain_event.set()
                continue

            if frame_type == FRAME_WINDOW:
                if len(payload) != 4:
                    await self.shutdown("invalid_window_frame")
                    return
                amount = struct.unpack(">I", payload)[0]
                if not amount:
                    await self.shutdown("zero_window_update")
                    return
                if stream is None:
                    if stream_id in self._closed_id_set:
                        continue
                    await self.shutdown("window_for_unknown_stream")
                    return
                if amount > INITIAL_WINDOW - stream.send_credit:
                    await self.shutdown("window_overflow")
                    return
                stream.send_credit += amount
                stream.window_event.set()
                continue

            if frame_type == FRAME_CLOSE:
                if payload:
                    await self.shutdown("invalid_close_frame")
                    return
                if stream is None:
                    if stream_id in self._closed_id_set:
                        continue
                    await self.shutdown("close_for_unknown_stream")
                    return
                await self._close_stream(stream_id, notify=False)
                continue

            await self.shutdown("unknown_frame_type")
            return

    async def _expire_uninitialised_stream(self, stream: StreamState) -> None:
        """Close OPEN streams that never finish their 64-byte MTProxy handshake."""
        try:
            await asyncio.sleep(HANDSHAKE_TIMEOUT_SECONDS)
            if not self.closed and not stream.closed and stream.writer is None:
                await self._close_stream(stream.stream_id, notify=True)
        except asyncio.CancelledError:
            raise

    async def _drain_uplink(self, stream: StreamState) -> None:
        try:
            while not self.closed and not stream.closed:
                if self.is_authorized is not None and not self.is_authorized(self.user_id):
                    await self.shutdown("authorization_revoked")
                    return
                if not stream.queue:
                    stream.drain_event.clear()
                    await stream.drain_event.wait()
                    continue
                payload = stream.queue.popleft()
                stream.queued_bytes -= len(payload)
                self._pending_session_bytes -= len(payload)
                self._pending_session_items -= 1
                try:
                    await self._write_client_payload(stream, payload)
                finally:
                    if self._release_pending is not None:
                        self._release_pending(len(payload), 1)
        except asyncio.CancelledError:
            raise
        except (OSError, asyncio.TimeoutError, ValueError) as exc:
            logger.debug("TWP uplink stream failed (%s): %s", stream.stream_id, exc)
            await self._close_stream(stream.stream_id, notify=True)
        except Exception:
            logger.exception("Unexpected TWP uplink failure for stream %s", stream.stream_id)
            await self._close_stream(stream.stream_id, notify=True)

    async def _write_client_payload(self, stream: StreamState, payload: bytes) -> None:
        if stream.writer is None:
            needed = 64 - len(stream.handshake)
            take = min(needed, len(payload))
            stream.handshake.extend(payload[:take])
            remainder = payload[take:]
            if len(stream.handshake) < 64:
                return
            client_crypto = decode_client_handshake(bytes(stream.handshake), self.user_secret)
            if self.on_throttle is not None:
                await self.on_throttle(self.user_id, 64)
            if self.on_bytes is not None:
                accepted = await self.on_bytes(self.user_id, 64, 0, self.token, True)
                if accepted != 64:
                    raise RelayProtocolError("traffic quota is insufficient for the MTProxy handshake")
            backend_crypto = create_backend_handshake(
                client_crypto.dc_tag, client_crypto.dc_id, self.backend_secret
            )
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(self.backend_host, self.backend_port),
                timeout=BACKEND_CONNECT_TIMEOUT_SECONDS,
            )
            stream.reader = reader
            stream.writer = writer
            stream.client_crypto = client_crypto
            stream.backend_crypto = backend_crypto
            writer.write(backend_crypto.handshake)
            await asyncio.wait_for(writer.drain(), timeout=BACKEND_WRITE_TIMEOUT_SECONDS)
            stream.handshake.clear()
            await self._grant_receive_window(stream, 64)
            stream.reader_task = asyncio.create_task(self._read_backend(stream))
            handshake_task = stream.handshake_task
            stream.handshake_task = None
            if handshake_task is not None and handshake_task is not asyncio.current_task():
                handshake_task.cancel()
            if not remainder:
                return
            payload = remainder

        if stream.client_crypto is None or stream.backend_crypto is None or stream.writer is None:
            raise RuntimeError("relay stream handshake did not initialise")
        consumed = 0
        for offset in range(0, len(payload), DATA_CHUNK):
            requested = payload[offset:offset + DATA_CHUNK]
            if self.on_throttle is not None:
                await self.on_throttle(self.user_id, len(requested))
            accepted = len(requested)
            if self.on_bytes is not None:
                accepted = await self.on_bytes(self.user_id, len(requested), 0, self.token, False)
            if accepted <= 0:
                raise RelayProtocolError("traffic quota reached")
            chunk = requested[:accepted]
            clear = stream.client_crypto.inbound.update(chunk)
            encrypted = stream.backend_crypto.outbound.update(clear)
            stream.writer.write(encrypted)
            await asyncio.wait_for(stream.writer.drain(), timeout=BACKEND_WRITE_TIMEOUT_SECONDS)
            consumed += accepted
            if accepted < len(requested):
                await self._close_stream(stream.stream_id, notify=True)
                return
        await self._grant_receive_window(stream, consumed)

    async def _grant_receive_window(self, stream: StreamState, amount: int) -> None:
        if amount <= 0 or stream.closed or self.closed:
            return
        if stream.receive_window + amount > INITIAL_WINDOW:
            raise RelayProtocolError("receive window overflow")
        stream.receive_window += amount
        await self._emit(FRAME_WINDOW, stream.stream_id, struct.pack(">I", amount))

    async def _read_backend(self, stream: StreamState) -> None:
        try:
            while not self.closed and not stream.closed:
                if self.is_authorized is not None and not self.is_authorized(self.user_id):
                    await self.shutdown("authorization_revoked")
                    return
                if stream.reader is None or stream.writer is None:
                    break
                while stream.send_credit <= 0 and not stream.closed and not self.closed:
                    stream.window_event.clear()
                    await stream.window_event.wait()
                if stream.closed or self.closed:
                    break
                read_size = min(DATA_CHUNK, stream.send_credit)
                data = await stream.reader.read(read_size)
                if not data:
                    break
                self.touch()
                requested = len(data)
                accepted = requested
                if self.on_bytes is not None:
                    accepted = await self.on_bytes(self.user_id, 0, requested, self.token, False)
                if accepted <= 0:
                    await self._close_stream(stream.stream_id, notify=True)
                    return
                data = data[:accepted]
                if self.on_throttle is not None:
                    await self.on_throttle(self.user_id, len(data))
                stream.send_credit -= len(data)
                if stream.backend_crypto is None or stream.client_crypto is None:
                    raise RuntimeError("relay crypto state is missing")
                clear = stream.backend_crypto.inbound.update(data)
                encrypted = stream.client_crypto.outbound.update(clear)
                await self._emit(FRAME_DATA, stream.stream_id, encrypted)
                if accepted < requested:
                    await self._close_stream(stream.stream_id, notify=True)
                    return
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.debug("TWP downlink stream failed (%s): %s", stream.stream_id, exc)
        finally:
            if not self.closed and not stream.closed:
                await self._close_stream(stream.stream_id, notify=True)

    async def _emit(self, frame_type: int, stream_id: int, payload: bytes = b"") -> None:
        sender = self._send
        if self.closed or sender is None:
            return
        frame = encode_frame(frame_type, stream_id, payload)
        async with self._send_lock:
            if self.closed or self._send is None:
                return
            await self._send(frame)

    def _remember_closed(self, stream_id: int) -> None:
        if stream_id in self._closed_id_set:
            return
        if len(self.closed_ids) == self.closed_ids.maxlen:
            oldest = self.closed_ids.popleft()
            self._closed_id_set.discard(oldest)
        self.closed_ids.append(stream_id)
        self._closed_id_set.add(stream_id)

    async def _close_stream(self, stream_id: int, *, notify: bool) -> None:
        stream = self.streams.pop(stream_id, None)
        self._remember_closed(stream_id)
        if stream is None:
            return
        stream.closed = True
        stream.drain_event.set()
        stream.window_event.set()
        current = asyncio.current_task()
        for task in (stream.drain_task, stream.reader_task, stream.handshake_task):
            if task is not None and task is not current and not task.done():
                task.cancel()
        discarded = sum(len(item) for item in stream.queue)
        discarded_items = len(stream.queue)
        self._pending_session_bytes = max(0, self._pending_session_bytes - discarded)
        self._pending_session_items = max(0, self._pending_session_items - discarded_items)
        if self._release_pending is not None and discarded:
            self._release_pending(discarded, discarded_items)
        stream.queue.clear()
        stream.queued_bytes = 0
        writer = stream.writer
        if writer is not None:
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass
        if notify and not self.closed:
            await self._emit(FRAME_CLOSE, stream_id)

    async def shutdown(self, reason: str = "shutdown") -> None:
        if self.closed:
            return
        self.closed = True
        self.closed_event.set()
        for stream_id in list(self.streams):
            await self._close_stream(stream_id, notify=False)
        self._send = None
        logger.debug("TWP session closed (%s) user=%s", reason, self.user_id)


class SessionRegistry:
    """Process-local session registry; deployment must run one ASGI worker."""

    def __init__(self, signing_key_provider: Callable[[], bytes]):
        self._key_provider = signing_key_provider
        self._sessions: dict[str, RelaySession] = {}
        self._lock = asyncio.Lock()
        self._used_bootstraps: dict[str, float] = {}
        self._pending_global_bytes = 0
        self._pending_global_items = 0

    def _reserve_global_pending(self, amount: int, items: int) -> bool:
        # All callbacks execute on the owning ASGI event loop, so this
        # synchronous accounting is atomic with respect to other relay tasks.
        if (
            self._pending_global_bytes + amount > MAX_PENDING_BYTES_GLOBAL
            or self._pending_global_items + items > MAX_PENDING_ITEMS_GLOBAL
        ):
            return False
        self._pending_global_bytes += amount
        self._pending_global_items += items
        return True

    def _release_global_pending(self, amount: int, items: int) -> None:
        self._pending_global_bytes = max(0, self._pending_global_bytes - amount)
        self._pending_global_items = max(0, self._pending_global_items - items)

    def signing_key(self) -> bytes:
        key = self._key_provider()
        if not isinstance(key, bytes) or len(key) < 32:
            raise RuntimeError("TWP signing key is not available")
        return key

    async def consume_bootstrap(self, nonce: str, expires_at: float) -> bool:
        now = time.time()
        async with self._lock:
            self._used_bootstraps = {
                key: expiry for key, expiry in self._used_bootstraps.items() if expiry >= now
            }
            if nonce in self._used_bootstraps:
                return False
            if len(self._used_bootstraps) >= 10000:
                return False
            self._used_bootstraps[nonce] = expires_at
            return True

    async def create(
        self,
        host: str,
        user_id: str,
        user_secret: bytes,
        backend_secret: bytes,
        backend_host: str,
        backend_port: int,
        on_bytes: BytesCallback | None = None,
        is_authorized: Callable[[str], bool] | None = None,
        on_throttle: ThrottleCallback | None = None,
    ) -> RelaySession | None:
        token = create_session_token(self.signing_key(), host)
        session = RelaySession(
            token, user_id, user_secret, backend_secret, backend_host, backend_port,
            on_bytes=on_bytes,
            is_authorized=is_authorized,
            on_throttle=on_throttle,
            reserve_pending=self._reserve_global_pending,
            release_pending=self._release_global_pending,
        )
        async with self._lock:
            if len(self._sessions) >= MAX_LIVE_SESSIONS:
                return None
            if sum(1 for current in self._sessions.values() if current.user_id == str(user_id)) >= MAX_SESSIONS_PER_USER:
                return None
            self._sessions[token] = session
        return session

    async def get(self, token: str) -> RelaySession | None:
        async with self._lock:
            return self._sessions.get(token)

    async def drop(self, token: str, reason: str = "session_deleted") -> bool:
        async with self._lock:
            session = self._sessions.pop(token, None)
        if session is not None:
            await session.shutdown(reason)
            return True
        return False

    async def drop_user(self, user_id: str, reason: str = "user_revoked") -> int:
        uid = str(user_id)
        async with self._lock:
            tokens = [token for token, session in self._sessions.items() if session.user_id == uid]
            sessions = [self._sessions.pop(token) for token in tokens]
        for session in sessions:
            await session.shutdown(reason)
        return len(sessions)

    async def purge_expired(self) -> int:
        now = time.time()
        async with self._lock:
            tokens = [
                token for token, session in self._sessions.items()
                if session.closed or session.expires_at < now
            ]
            sessions = [self._sessions.pop(token) for token in tokens]
        for session in sessions:
            await session.shutdown("expired")
        return len(sessions)

    async def shutdown_all(self, reason: str = "application_shutdown") -> None:
        async with self._lock:
            sessions = list(self._sessions.values())
            self._sessions.clear()
            self._used_bootstraps.clear()
        for session in sessions:
            await session.shutdown(reason)

    async def count(self) -> int:
        async with self._lock:
            return len(self._sessions)

    async def users(self) -> set[str]:
        async with self._lock:
            return {session.user_id for session in self._sessions.values()}


BRIDGE_HTML = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer"><title>Telegram Web Proxy</title></head>
<body><main><p>Telegram Web Proxy connection bridge</p></main>
<script nonce="@@NONCE@@">
(()=>{'use strict';
const cfg=@@CONFIG@@;
let appPort=null, sessionToken='', socket=null, creating=false, stopped=false, timer=null;
const pending=[];let pendingBytes=0;
const bootstrapAbort=new AbortController();
const androidNonce=/^#android=([A-Za-z0-9_-]{43})$/.exec(location.hash)?.[1]||'';
history.replaceState(null,'','/');
function state(value){try{if(appPort)appPort.postMessage({t:'status',state:value})}catch{}}
function frameParts(buffer){
 const bytes=buffer instanceof Uint8Array?buffer:new Uint8Array(buffer);
 const out=[];let offset=0;
 while(offset<bytes.length){
  if(out.length>=4096||bytes.length-offset<8)throw Error('frame header');
  const view=new DataView(bytes.buffer,bytes.byteOffset+offset,8);
  const size=view.getUint32(4);
  if(size>1048576||offset+8+size>bytes.length)throw Error('frame length');
  out.push(bytes.slice(offset,offset+8+size).buffer);offset+=8+size;
 }
 if(!out.length)throw Error('empty frame batch');
 return out;
}
function deliver(buffer){for(const frame of frameParts(buffer))appPort.postMessage(frame,[frame])}
function stop(notify){
 if(stopped)return;stopped=true;clearTimeout(timer);bootstrapAbort.abort();pending.length=0;pendingBytes=0;
 try{if(socket)socket.close()}catch{}
 if(notify&&sessionToken){
  fetch(cfg.origin+'/api/v1/session',{method:'DELETE',headers:{Authorization:'Bearer '+sessionToken},mode:'same-origin',credentials:'omit',cache:'no-store',redirect:'error',referrerPolicy:'no-referrer',keepalive:true}).catch(()=>{});
 }
 try{if(appPort&&appPort.close)appPort.close()}catch{}
}
function failed(){if(stopped)return;state('failed');stop(!!sessionToken)}
async function createSession(firstBatch){
 try{
  const response=await fetch(cfg.origin+'/api/v1/session',{
   method:'POST',
   headers:{Authorization:'Bearer '+cfg.bootstrap,'Content-Type':'application/octet-stream','X-Carrier-Mode':'websocket'},
   body:firstBatch,mode:'same-origin',credentials:'omit',cache:'no-store',redirect:'error',referrerPolicy:'no-referrer',
   signal:bootstrapAbort.signal
  });
  if(!response.ok||response.headers.get('X-Carrier-Mode')!=='websocket')throw Error('session rejected');
  sessionToken=response.headers.get('X-Session-Token')||'';
  if(!/^[A-Za-z0-9_-]{43}$/.test(sessionToken))throw Error('session token');
  const welcome=await response.arrayBuffer();
  if(welcome.byteLength!==8||new Uint8Array(welcome)[0]!==0x11||new Uint8Array(welcome).slice(1).some(v=>v!==0))throw Error('welcome');
  if(stopped)return;
  // Telegram's client expects WELCOME only after the carrier is attached.
  // Opening the socket first avoids a race where the client starts sending
  // streams before the relay has accepted the WebSocket session.
  await openCarrier();
  if(stopped)return;
  deliver(welcome);
  state('connected');
 }catch(error){failed()}
}
function openCarrier(){
 return new Promise((resolve,reject)=>{
  const url=cfg.origin.replace(/^https:/,'wss:')+'/api/v1/ws';
  let opened=false,settled=false;
  const finish=(error)=>{
   if(settled)return;
   settled=true;
   clearTimeout(openingTimer);
   if(error)reject(error);else resolve();
  };
  const openingTimer=setTimeout(()=>{
   if(opened||settled)return;
   try{if(socket)socket.close()}catch{}
   finish(Error('websocket connect timeout'));
  },cfg.connectTimeout);
  socket=new WebSocket(url,'tproxy-v1.'+sessionToken);socket.binaryType='arraybuffer';
  socket.onopen=()=>{
   if(stopped){try{socket.close()}catch{};finish(Error('bridge stopped'));return}
   opened=true;clearTimeout(timer);timer=null;state('connected');
   try{
    for(const item of pending){
     if(socket.bufferedAmount+item.byteLength>cfg.maxBufferedBytes)throw Error('uplink buffer');
     socket.send(item);
    }
    pending.length=0;pendingBytes=0;
   }catch(error){finish(error);return}
   finish();
  };
  socket.onmessage=event=>{
   if(stopped)return;
   if(!(event.data instanceof ArrayBuffer)||!event.data.byteLength||event.data.byteLength>cfg.batchLimit){failed();return}
   try{deliver(event.data)}catch(error){failed()}
  };
  socket.onerror=()=>{if(!opened)finish(Error('websocket failed'))};
  socket.onclose=()=>{
   if(!opened){finish(Error('websocket closed during setup'));return}
   if(!stopped)failed();
  };
 });
}
function fromApp(data){
 if(stopped)return;
 if(data instanceof Uint8Array)data=data.buffer.slice(data.byteOffset,data.byteOffset+data.byteLength);
 if(data instanceof ArrayBuffer){
  if(!data.byteLength||data.byteLength>cfg.batchLimit){failed();return}
  try{frameParts(data)}catch(error){failed();return}
  if(!creating){creating=true;timer=setTimeout(failed,cfg.connectTimeout);createSession(data);return}
  if(!sessionToken||!socket||socket.readyState!==WebSocket.OPEN){
   if(pending.length>=cfg.maxPendingItems||pendingBytes+data.byteLength>cfg.maxBufferedBytes){failed();return}
   pending.push(data);pendingBytes+=data.byteLength;return;
  }
  if(socket.bufferedAmount+data.byteLength>cfg.maxBufferedBytes){failed();return}
  try{socket.send(data)}catch(error){failed()}
 }else if(data&&typeof data==='object'&&data.t==='close')stop(true);
}
function connectAppPort(port){appPort=port;appPort.onmessage=event=>fromApp(event.data);if(appPort.start)appPort.start();state('connecting')}
const nativeBridge=globalThis.TelegramWebProxy;
if(/^[A-Za-z0-9_-]{43}$/.test(androidNonce)&&nativeBridge&&typeof nativeBridge.postMessage==='function'){
 const adapter={
  onmessage:null,
  start(){},
  close(){try{nativeBridge.onmessage=null}catch{}},
  postMessage(value){
   if(value instanceof ArrayBuffer||value instanceof Uint8Array){for(const frame of frameParts(value))nativeBridge.postMessage(frame)}
   else nativeBridge.postMessage(JSON.stringify(value));
  }
 };
 nativeBridge.onmessage=event=>{
  let value=event.data;
  if(typeof value==='string'){try{value=JSON.parse(value)}catch{return}}
  if(adapter.onmessage)adapter.onmessage({data:value});
 };
 connectAppPort(adapter);
 nativeBridge.postMessage(JSON.stringify({t:'tproxy-android-init',v:1,nonce:androidNonce}));
}
addEventListener('message',event=>{
 if(stopped||appPort||event.source!==parent||event.data===null||typeof event.data!=='object')return;
 const keys=Object.keys(event.data).sort();
 if(keys.length!==2||keys[0]!=='t'||keys[1]!=='v'||event.data.t!=='tproxy-init'||event.data.v!==1||!event.ports||event.ports.length!==1)return;
 try{
  const origin=new URL(event.origin);
  if(origin.protocol!=='http:'||origin.hostname!=='127.0.0.1'||!origin.port||origin.origin!==event.origin)return;
 }catch(error){return}
 connectAppPort(event.ports[0]);
},{once:false});
addEventListener('pagehide',()=>stop(true),{once:true});
})();
</script></body></html>"""


def render_bridge_page(host: str, bootstrap: str) -> tuple[str, str]:
    safe_host = str(host or "").lower()
    if not re.fullmatch(r"[a-z0-9.-]{1,253}", safe_host):
        raise ValueError("invalid Web Proxy hostname")
    nonce = b64url(secrets.token_bytes(18))
    config = json.dumps({
        "origin": "https://" + safe_host,
        "bootstrap": bootstrap,
        "batchLimit": MAX_WS_MESSAGE,
        "maxPendingItems": 1024,
        "maxBufferedBytes": 32 * 1024 * 1024,
        "connectTimeout": 15000,
    }, separators=(",", ":")).replace("<", "\\u003c")
    html = BRIDGE_HTML.replace("@@NONCE@@", nonce).replace("@@CONFIG@@", config)
    csp = (
        "default-src 'none'; "
        f"script-src 'nonce-{nonce}'; "
        f"connect-src https://{safe_host} wss://{safe_host}; "
        "base-uri 'none'; form-action 'none'; img-src 'none'; "
        "object-src 'none'; style-src 'none'; worker-src 'none'; "
        "frame-ancestors http://127.0.0.1:*; sandbox allow-same-origin allow-scripts"
    )
    return html, csp
