import asyncio
import base64
import json
import os
import hashlib
import hmac
import secrets
import signal
import string
import time
import aiofiles
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from urllib.parse import quote, urlencode
from public_host import configured_public_host
from collections import deque, defaultdict
from pathlib import Path

from fastapi import FastAPI, Request, HTTPException, WebSocket, WebSocketDisconnect, Depends
from fastapi.responses import Response, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
from concurrent.futures import ThreadPoolExecutor
import httpx
import logging
import re

from inbound_registry import (
    BUILTIN_INBOUND_BY_PROTOCOL,
    BUILTIN_INBOUND_IDS,
    CREATABLE_PROTOCOLS,
    create_inbound_record,
    ensure_builtin_inbounds,
    ensure_legacy_inbound,
    migrate_legacy_links,
    public_inbound,
)

from webproxy import native_relay as native_twp

# Fix __main__ vs main circular-import behavior
import sys as _sys
if __name__ == "__main__" and "main" not in _sys.modules:
    _sys.modules["main"] = _sys.modules["__main__"]

# Console log level. Per-connection chatter (client connected / target opened /
# socket closed) is logged at DEBUG, so by default the console only shows
# startup info plus real warnings and errors. Set LOG_LEVEL=DEBUG to see everything.
_LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").strip().upper()
logging.basicConfig(
    level=getattr(logging, _LOG_LEVEL, logging.INFO),
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("OMIDIRAN_PANEL")

# Optional Xray Core process manager; enabled by the migration Docker image.
XRAY_MANAGER = None

_NORM_RE = [
    (re.compile(r"\[[^\]]{0,40}\]"), "[]"),                                  # [conn_id], [ip]
    (re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F-]{27}\b"), "<uuid>"),           # full uuid
    (re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b"), "<ip>"),                    # ipv4
    (re.compile(r"\b[0-9a-fA-F]{6,}\b"), "<id>"),                             # hex ids
    (re.compile(r"\d+"), "#"),                                                # numbers / ports
]

def normalize_log_text(text: str) -> str:
    """Collapse ids / IPs / numbers so that repeated messages share one key."""
    t = str(text or "")
    for rx, rep in _NORM_RE:
        t = rx.sub(rep, t)
    return re.sub(r"\s+", " ", t).strip().lower()[:300]

class _RepeatFilter(logging.Filter):
    """Console: print a repeated WARNING/ERROR once, then summarise how many were hidden."""
    def __init__(self, window: float = 60.0):
        super().__init__()
        self.window = window
        self.seen: dict = {}

    def filter(self, record: logging.LogRecord) -> bool:
        if record.levelno < logging.WARNING:
            return True
        try:
            msg = record.getMessage()
            key = (record.name, record.levelno, normalize_log_text(msg))
            now = time.monotonic()
            ent = self.seen.get(key)
            if ent and now - ent[0] < self.window:
                ent[1] += 1
                return False
            if ent and ent[1]:
                record.msg = f"{msg}  (+{ent[1]} similar in the last {int(now - ent[0])}s)"
                record.args = ()
            self.seen[key] = [now, 0]
            if len(self.seen) > 500:
                cutoff = now - self.window
                self.seen = {k: v for k, v in self.seen.items() if v[0] >= cutoff}
        except Exception:
            pass
        return True

class _UvicornNoiseFilter(logging.Filter):
    """Hide uvicorn's per-request access lines and per-websocket open/close lines."""
    _DROP = ("connection open", "connection closed", "[accepted]", "WebSocket /")

    def filter(self, record: logging.LogRecord) -> bool:
        if record.levelno >= logging.WARNING:
            return True
        if _LOG_LEVEL == "DEBUG":
            return True
        if record.name == "uvicorn.access":
            try:  # args = (client, method, path, http_version, status_code)
                return int(record.args[4]) >= 500
            except Exception:
                return False
        msg = record.getMessage()
        return not any(tok in msg for tok in self._DROP)

def _quiet_third_party_loggers() -> None:
    # httpx logs one INFO line per outgoing request (Telegram bot polling, server-info
    # lookups, ...) and the URL can contain the bot token -> keep them off the console.
    if _LOG_LEVEL == "DEBUG":
        return
    for name in ("httpx", "httpcore", "websockets", "websockets.server", "asyncio"):
        logging.getLogger(name).setLevel(logging.WARNING)

def _install_console_filters() -> None:
    _quiet_third_party_loggers()
    for h in logging.getLogger().handlers:
        for f in [f for f in h.filters if isinstance(f, _RepeatFilter)]:
            h.removeFilter(f)
        h.addFilter(_RepeatFilter())
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        lg = logging.getLogger(name)
        for f in [f for f in lg.filters if isinstance(f, _UvicornNoiseFilter)]:
            lg.removeFilter(f)
        lg.addFilter(_UvicornNoiseFilter())

_install_console_filters()

IRAN_TZ = ZoneInfo("Asia/Tehran")

# ══ Browser vs Client detection ══
import re as _re

_BROWSER_UA_RE = _re.compile(
    r"Mozilla|Chrome|Firefox|Safari|Edge|Opera|Brave|Vivaldi|MSIE|Trident|SamsungBrowser|MiuiBrowser|OPR/|YaBrowser|DuckDuckBot",
    _re.IGNORECASE
)
_CLIENT_UA_HINTS = (
    "v2ray", "nekobox", "neko", "clash", "sing-box", "singbox", "streisand",
    "shadowrocket", "hiddify", "foxray", "mihomo", "surge", "quantumult",
    "loon", "stash", "v2rayn", "shadowsocks", "trojan", "okhttp",
    "python-requests", "go-http-client", "curl", "wget", "postmanruntime",
    "telegrambot", "axios", "node-fetch", "deno", "bun",
)

def is_browser_request(request: Request) -> bool:
    """Detect whether a request came from a browser or a proxy client.
    Browser → True → HTML UI; client → False → base64."""
    ua = (request.headers.get("user-agent") or "").strip()
    if not ua:
        return False  # Empty UA is treated as a client
    
    ua_low = ua.lower()
    
    # Client hint detected → treat as client
    for hint in _CLIENT_UA_HINTS:
        if hint in ua_low:
            return False
    
    # Accept: text/html → treat as browser
    accept = (request.headers.get("accept") or "").lower()
    if "text/html" in accept:
        return True
    
    # Browser-like UA → treat as browser
    if _BROWSER_UA_RE.search(ua):
        return True
    
    # Otherwise treat as client
    return False

# ── Startup / Shutdown ────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan with verified persistent state and periodic autosave."""
    global http_client, autosave_task, XRAY_MANAGER, NATIVE_TWP_REGISTRY, NATIVE_TWP_SWEEPER_TASK
    # ── Startup ──
    limits = httpx.Limits(max_connections=500, max_keepalive_connections=100)
    timeout = httpx.Timeout(30.0, connect=10.0)
    http_client = httpx.AsyncClient(
        limits=limits, timeout=timeout, follow_redirects=True,
    )

    # Persistence must be available before the panel starts serving traffic.
    await verify_persistence()
    await load_state()
    # Keep the backwards-compatible default user, then normalize the registry
    # to the four fixed, read-only WebSocket profiles before Xray starts.
    await ensure_default_link()
    async with INBOUND_ASSIGN_LOCK:
        async with INBOUNDS_LOCK:
            async with LINKS_LOCK:
                builtin_changed = ensure_builtin_inbounds(INBOUNDS, LINKS)
            builtin_changed = ensure_telegram_webproxy_inbound(INBOUNDS) or builtin_changed
    if builtin_changed:
        await save_state()

    # Keep the built-in VIP account provisioned with the complete four-protocol
    # set before Xray starts, using one shared Xray Client ID across all profiles.
    await ensure_default_user_profiles()
    # Initialise the selected Telegram Web Proxy runtime. Native mode keeps a
    # single fixed MTProxy backend secret and never writes per-user profiles.
    if webproxy_runtime_configured() and webproxy_native_enabled():
        _webproxy_signing_key()
        _webproxy_backend_secret_bytes()
        NATIVE_TWP_REGISTRY = _native_twp_registry()
        NATIVE_TWP_SWEEPER_TASK = asyncio.create_task(
            _native_twp_session_sweeper(), name="omid-native-twp-sweeper"
        )
    elif webproxy_runtime_configured():
        await sync_webproxy_profile_file(reload_runtime=False)

    # Start Xray only in deployments that explicitly enable the migration.
    # The manager binds both its WS ingress and management API to loopback.
    if os.environ.get("XRAY_ENABLED", "0").strip().lower() in {"1", "true", "yes", "on"}:
        from xray_manager import XrayManager
        XRAY_MANAGER = XrayManager()
        await XRAY_MANAGER.start(LINKS, INBOUNDS)

    await _tg_start_bot()
    autosave_task = asyncio.create_task(_autosave_loop(), name="omid-state-autosave")
    log_activity("system", "Server started", "ok")
    logger.info(
        f"OMID-IRAN PANEL v3.0.0 started on port {CONFIG['port']} "
        f"| DATA_DIR={DATA_DIR} | STATE_FILE={DATA_FILE}"
    )

    yield  # Application runs while suspended here

    # ── Shutdown ──
    if autosave_task:
        autosave_task.cancel()
        try:
            await autosave_task
        except asyncio.CancelledError:
            pass
        autosave_task = None

    if NATIVE_TWP_SWEEPER_TASK:
        NATIVE_TWP_SWEEPER_TASK.cancel()
        try:
            await NATIVE_TWP_SWEEPER_TASK
        except asyncio.CancelledError:
            pass
        NATIVE_TWP_SWEEPER_TASK = None
    if NATIVE_TWP_REGISTRY is not None:
        await NATIVE_TWP_REGISTRY.shutdown_all("application_shutdown")
        NATIVE_TWP_REGISTRY = None
        NATIVE_TWP_CONNECTIONS.clear()

    # Final synchronous save before the process exits.
    await save_state()
    if XRAY_MANAGER is not None:
        await XRAY_MANAGER.stop()
        XRAY_MANAGER = None
    await _tg_stop_bot()
    if http_client:
        await http_client.aclose()

app = FastAPI(
    title="OMID-IRAN PANEL",
    docs_url=None,
    redoc_url=None,
    lifespan=lifespan,  # FastAPI lifespan handler
)

# ── Persistence ───────────────────────────────────────────────────────────────
_configured_data_dir = (os.environ.get("DATA_DIR") or "/data").strip()
DATA_DIR = Path(_configured_data_dir).expanduser()
DATA_FILE = DATA_DIR / "gateway_state.json"
SECRET_FILE = DATA_DIR / "gateway_secret.key"
SAVE_LOCK = asyncio.Lock()
autosave_task: asyncio.Task | None = None
try:
    PERSISTENCE_INTERVAL = max(5, int(os.environ.get("PERSISTENCE_INTERVAL", "15")))
except (TypeError, ValueError):
    PERSISTENCE_INTERVAL = 15

def _load_or_create_secret() -> str:
    """Persist SECRET_KEY so passwords and sessions remain stable across restarts.
    If SECRET_KEY is not provided through the environment, a generated secret is
    stored on disk and reused on subsequent service restarts."""
    env_secret = os.environ.get("SECRET_KEY")
    if env_secret:
        return env_secret
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if SECRET_FILE.exists():
            existing = SECRET_FILE.read_text(encoding="utf-8").strip()
            if existing:
                return existing
        new_secret = secrets.token_urlsafe(32)
        SECRET_FILE.write_text(new_secret, encoding="utf-8")
        return new_secret
    except Exception as e:
        logger.warning(f"Could not persist SECRET_KEY, sessions/password may reset on restart: {e}")
        return secrets.token_urlsafe(32)

CONFIG = {
    "port": int(os.environ.get("PORT", 8000)),
    "secret": _load_or_create_secret(),
    "host": configured_public_host() or "localhost",
}

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_DISK_EXECUTOR = ThreadPoolExecutor(max_workers=1, thread_name_prefix="omid-disk")

def _dump_and_write_state(path: Path, data: dict) -> int:
    payload = json.dumps(data, ensure_ascii=False, indent=2)
    _write_state_file_sync(path, payload)
    return len(payload)

def _write_state_file_sync(path: Path, payload: str) -> None:
    """Atomically write state to disk and force it through the filesystem cache."""
    tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(payload)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)

    # fsync the directory entry as well. This is supported on Linux/Railway.
    try:
        dir_fd = os.open(str(path.parent), os.O_DIRECTORY)
    except (AttributeError, OSError):
        dir_fd = None
    if dir_fd is not None:
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)

async def verify_persistence() -> None:
    """Verify storage. On Vercel, fall back to its writable temporary directory.

    IMPORTANT: /tmp on Vercel is ephemeral and instance-local. This fallback only
    prevents startup from crashing; it does NOT provide durable/shared state. Use
    Railway with a mounted /data volume (or an external database) for production.
    """
    global DATA_DIR, DATA_FILE, SECRET_FILE

    async def probe_dir(path: Path) -> None:
        await asyncio.to_thread(path.mkdir, parents=True, exist_ok=True)
        probe = path / f".omid_persistence_probe_{os.getpid()}"
        await asyncio.to_thread(probe.write_text, "ok", encoding="utf-8")
        await asyncio.to_thread(probe.unlink)

    try:
        await probe_dir(DATA_DIR)
        logger.info(f"Persistence ready: {DATA_DIR} (state: {DATA_FILE})")
        return
    except OSError as e:
        logger.warning(f"Configured DATA_DIR is not writable ({DATA_DIR}): {e}")
        if not (os.environ.get("VERCEL") or os.environ.get("NOW_REGION")):
            logger.error(f"Persistent storage is NOT writable: {DATA_DIR}: {e}")
            raise RuntimeError(f"Persistent storage is not writable: {DATA_DIR}") from e

    # Vercel Functions have a read-only deployment filesystem; /tmp is writable
    # but temporary and not shared across instances. Never use /temp/data here.
    fallback = Path("/tmp/omid-panel-data")
    try:
        await probe_dir(fallback)
    except OSError as e:
        logger.exception("Vercel temporary storage is not writable either")
        raise RuntimeError("Neither configured DATA_DIR nor Vercel /tmp is writable") from e

    DATA_DIR = fallback
    DATA_FILE = DATA_DIR / "gateway_state.json"
    SECRET_FILE = DATA_DIR / "gateway_secret.key"
    logger.warning(
        "Using ephemeral Vercel storage at %s. State may disappear between invocations; "
        "this is a startup workaround, not durable production storage.", DATA_DIR
    )

async def load_state():
    global LINKS, AUTH, SUBS, WEBPROXY_ASSIGNMENTS
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if not DATA_FILE.exists():
            logger.info(f"No saved state found at {DATA_FILE}; starting with fresh state")
            return

        async with aiofiles.open(DATA_FILE, "r", encoding="utf-8") as f:
            raw = await f.read()
        data = json.loads(raw)

        LINKS.update(data.get("links", {}))
        saved_webproxy = data.get("webproxy_assignments", {})
        if isinstance(saved_webproxy, dict):
            WEBPROXY_ASSIGNMENTS.update({str(key): dict(value) for key, value in saved_webproxy.items() if isinstance(value, dict)})
        # Migrate protocol values from older panel builds.
        for _uid, _link in LINKS.items():
            _link["protocol"] = normalize_protocol(_link.get("protocol"))
            if _link.get("protocol", "").startswith("trojan-") and not _link.get("password"):
                _link["password"] = generate_trojan_password()
        # Add a stable inbound_id to legacy users without rotating any credential,
        # subscription token, quota, expiry or traffic counter.
        INBOUNDS.update(migrate_legacy_links(LINKS, data.get("inbounds", {})))
        SUBS.update(data.get("subs", {}))
        if "username" in data and str(data["username"]).strip():
            AUTH["username"] = str(data["username"]).strip()
        if "password_hash" in data:
            AUTH["password_hash"] = data["password_hash"]
        if "telegram" in data:
            tg = data["telegram"]
            if "bot_token" in tg:
                TELEGRAM["bot_token"] = str(tg.get("bot_token") or "").strip()
            if "admin_ids" in tg:
                TELEGRAM["admin_ids"] = str(tg.get("admin_ids") or "").strip()
            TELEGRAM["enabled"] = bool(TELEGRAM["bot_token"])
        logger.info(
            f"State loaded: {len(LINKS)} links, {len(SUBS)} subs "
            f"from {DATA_FILE}"
        )
    except Exception as e:
        logger.exception(f"Could not load state from {DATA_FILE}: {e}")
        # Do not silently pretend persistence is healthy. The server can still
        # start, but the exact path/error is now visible in Railway logs.

async def save_state():
    """Persist the complete panel state atomically and durably."""
    async with SAVE_LOCK:
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)

            # Snapshot under the same locks used by the mutation paths so a
            # concurrent request cannot produce a partial/inconsistent JSON file.
            async with LINKS_LOCK:
                links_snapshot = {k: dict(v) for k, v in LINKS.items()}
            async with SUBS_LOCK:
                subs_snapshot = {k: dict(v) for k, v in SUBS.items()}
            async with INBOUNDS_LOCK:
                inbounds_snapshot = {k: dict(v) for k, v in INBOUNDS.items()}
            async with WEBPROXY_ASSIGNMENTS_LOCK:
                webproxy_assignments_snapshot = {k: dict(v) for k, v in WEBPROXY_ASSIGNMENTS.items()}

            data = {
                "links": links_snapshot,
                "inbounds": inbounds_snapshot,
                "webproxy_assignments": webproxy_assignments_snapshot,
                "subs": subs_snapshot,
                "username": AUTH["username"],
                "password_hash": AUTH["password_hash"],
                "telegram": dict(TELEGRAM),
                "saved_at": datetime.now().isoformat(),
            }
            # Serialize + fsync on a DEDICATED single thread. Using the default
            # executor here let slow fsyncs on the Railway volume starve the
            # threads that asyncio.open_connection() needs for DNS lookups,
            # which froze every relay (WS and XHTTP) at the same time.
            loop = asyncio.get_running_loop()
            size = await loop.run_in_executor(
                _DISK_EXECUTOR, _dump_and_write_state, DATA_FILE, data
            )
            logger.debug(f"State saved: {DATA_FILE} ({size} bytes)")
        except Exception as e:
            logger.exception(f"Could not save state to {DATA_FILE}: {e}")

# ── Coalesced, non-blocking save (used by relays on every connection close) ──
# Previously every closed tunnel spawned its own full save_state() (JSON dump +
# fsync of file and directory). Under normal browsing that is dozens of full
# rewrites per second, which starves the event loop/threads and made all
# tunnels stall together. request_save() merges any burst into ONE write.
SAVE_DEBOUNCE = 2.0
_save_task: asyncio.Task | None = None

async def _debounced_save() -> None:
    await asyncio.sleep(SAVE_DEBOUNCE)
    await save_state()

def request_save() -> None:
    """Schedule a state save without blocking; bursts collapse into one write.
    Must be called from the event loop. The periodic autosave remains the
    safety net for anything that changes while a save is already running."""
    global _save_task
    if _save_task is not None and not _save_task.done():
        return
    _save_task = asyncio.create_task(_debounced_save(), name="omid-state-save")

async def _autosave_loop() -> None:
    """Periodic safety net for abrupt deploy/restart cases where shutdown hooks
    are not given enough time to run."""
    while True:
        await asyncio.sleep(PERSISTENCE_INTERVAL)
        await save_state()



def _env_truthy(name: str, default: str = "0") -> bool:
    return os.environ.get(name, default).strip().lower() in {"1", "true", "yes", "on"}


def webproxy_native_enabled() -> bool:
    """Whether the in-process relay is selected instead of the legacy Go relay."""
    return _env_truthy("WEBPROXY_NATIVE_RELAY")


_WEBPROXY_SIGNING_KEY_CACHE: bytes | None = None


def _webproxy_signing_key() -> bytes:
    """Load or atomically create an independent, persistent TWP token-signing key."""
    global _WEBPROXY_SIGNING_KEY_CACHE
    if _WEBPROXY_SIGNING_KEY_CACHE is not None:
        return _WEBPROXY_SIGNING_KEY_CACHE

    configured = os.environ.get("WEBPROXY_SIGNING_KEY", "").strip()
    if configured:
        key = configured.encode("utf-8")
        if len(key) < 32:
            raise RuntimeError("WEBPROXY_SIGNING_KEY must contain at least 32 bytes.")
        _WEBPROXY_SIGNING_KEY_CACHE = key
        return key

    key_path = DATA_DIR / "webproxy" / "native-signing.key"
    key_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        key = key_path.read_bytes()
    except FileNotFoundError:
        generated = secrets.token_bytes(32)
        try:
            fd = os.open(str(key_path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            key = key_path.read_bytes()
        else:
            try:
                with os.fdopen(fd, "wb") as handle:
                    handle.write(generated)
                    handle.flush()
                    os.fsync(handle.fileno())
                os.chmod(key_path, 0o600)
                try:
                    dir_fd = os.open(str(key_path.parent), os.O_DIRECTORY)
                except (AttributeError, OSError):
                    dir_fd = None
                if dir_fd is not None:
                    try:
                        os.fsync(dir_fd)
                    finally:
                        os.close(dir_fd)
            except Exception:
                key_path.unlink(missing_ok=True)
                raise
            key = generated
    if len(key) != 32:
        raise RuntimeError("The persisted native Web Proxy signing key is invalid.")
    try:
        os.chmod(key_path, 0o600)
    except OSError:
        pass
    _WEBPROXY_SIGNING_KEY_CACHE = key
    return key


def _webproxy_backend_secret_bytes() -> bytes:
    """Read the fixed private MTProxy secret created by the container supervisor."""
    configured_path = os.environ.get("WEBPROXY_BACKEND_SECRET_FILE", "").strip()
    secret_path = Path(configured_path) if configured_path else DATA_DIR / "webproxy" / "backend-secret"
    try:
        value = secret_path.read_text(encoding="ascii").strip().lower()
    except OSError as exc:
        raise RuntimeError("The native Web Proxy backend secret file is unavailable.") from exc
    return native_twp.decode_proxy_secret(value)


def _native_twp_registry():
    global NATIVE_TWP_REGISTRY
    if NATIVE_TWP_REGISTRY is None:
        NATIVE_TWP_REGISTRY = native_twp.SessionRegistry(_webproxy_signing_key)
    return NATIVE_TWP_REGISTRY


def _native_webproxy_user_allowed(user_id: str) -> bool:
    """Check current assignment, Inbound state, account, expiry and logical quota."""
    if not webproxy_native_enabled() or not webproxy_runtime_configured():
        return False
    inbound = INBOUNDS.get(WEBPROXY_INBOUND_ID) or {}
    if not inbound or not bool(inbound.get("enabled", True)):
        return False
    uid = str(user_id or "")
    if not uid or uid not in WEBPROXY_ASSIGNMENTS:
        return False
    user_profiles = [
        link for key, link in LINKS.items()
        if str(link.get("user_group_id") or key) == uid
    ]
    return bool(user_profiles) and any(is_link_allowed(link) for link in user_profiles)


async def _native_twp_account(
    user_id: str,
    uplink: int,
    downlink: int,
    session_token: str,
    atomic: bool = False,
) -> int:
    """Atomically reserve logical-user quota and account relayed Web Proxy bytes."""
    total = max(0, int(uplink or 0)) + max(0, int(downlink or 0))
    if total <= 0:
        return 0
    uid = str(user_id)
    from quota_policy import quota_allowance

    async with LINKS_LOCK:
        user_profiles = [
            (key, link) for key, link in LINKS.items()
            if str(link.get("user_group_id") or key) == uid
        ]
        if not user_profiles or not any(is_link_allowed(link) for _key, link in user_profiles):
            return 0

        primary_id, primary = user_profiles[0]
        quota_link = dict(primary)
        quota_link["used_bytes"] = logical_user_used_bytes(primary)
        accepted = quota_allowance(quota_link, total)
        # A first 64-byte MTProxy handshake is indivisible: don't charge a
        # partial header that cannot be sent to the backend.
        if accepted <= 0 or (atomic and accepted < total):
            return 0

        primary["used_bytes"] = max(0, int(primary.get("used_bytes", 0) or 0)) + accepted
        accepted_up = min(max(0, int(uplink or 0)), accepted)
        accepted_down = min(
            max(0, int(downlink or 0)), max(0, accepted - accepted_up)
        )
        primary["up_bytes"] = max(0, int(primary.get("up_bytes", 0) or 0)) + accepted_up
        primary["down_bytes"] = max(0, int(primary.get("down_bytes", 0) or 0)) + accepted_down
        stats["total_bytes"] += accepted
        hourly_traffic[datetime.now(IRAN_TZ).strftime("%H:00")] += accepted
        connection_id = NATIVE_TWP_CONNECTIONS.get(str(session_token))
        if connection_id:
            connection = connections.get(connection_id)
            if connection is not None:
                connection["bytes"] = max(0, int(connection.get("bytes", 0) or 0)) + accepted

    request_save()
    return accepted


async def _native_twp_throttle(user_id: str, amount: int) -> None:
    """Apply the same logical-user Token Bucket used by the Xray WS relays."""
    if amount <= 0:
        return
    profile_id = next(
        (
            key for key, link in LINKS.items()
            if str(link.get("user_group_id") or key) == str(user_id)
        ),
        None,
    )
    if profile_id is None:
        return
    from speed_limit import throttle as throttle_user_bytes
    await throttle_user_bytes(profile_id, amount)


async def _native_twp_session_sweeper() -> None:
    """Expire abandoned sessions and promptly revoke sessions after account changes."""
    registry = _native_twp_registry()
    while True:
        await asyncio.sleep(10)
        await registry.purge_expired()
        for user_id in await registry.users():
            if not _native_webproxy_user_allowed(user_id):
                await registry.drop_user(user_id, "user_no_longer_authorized")


async def _drop_native_webproxy_user(user_id: str, reason: str = "user_revoked") -> None:
    if webproxy_native_enabled() and NATIVE_TWP_REGISTRY is not None:
        await NATIVE_TWP_REGISTRY.drop_user(str(user_id), reason)


def webproxy_public_hostname() -> str:
    host = os.environ.get("WEBPROXY_PUBLIC_HOSTNAME", "").strip().lower()
    if not host or len(host) > 253 or not re.fullmatch(r"[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?", host):
        return ""
    labels = host.split(".")
    if len(labels) < 2 or any(
        not label or len(label) > 63 or label.startswith("-") or label.endswith("-")
        or not re.fullmatch(r"[a-z0-9-]+", label)
        for label in labels
    ):
        return ""
    return host


def webproxy_runtime_configured() -> bool:
    return _env_truthy("WEBPROXY_ENABLED") and bool(webproxy_public_hostname())


def ensure_telegram_webproxy_inbound(inbounds: dict[str, dict]) -> bool:
    """Create the fifth system-managed service record without exposing it to Xray."""
    previous = inbounds.get(WEBPROXY_INBOUND_ID, {})
    record = dict(previous)
    record.update({
        "id": WEBPROXY_INBOUND_ID,
        "remark": "Telegram Web Proxy",
        "protocol": "telegram-webproxy",
        "family": "telegram",
        "transport": "websocket",
        "security": "tls",
        "port": 443,
        "internal_port": int(os.environ.get("WEBPROXY_APP_PORT", "8100") or 8100) if webproxy_native_enabled() else int(os.environ.get("WEBPROXY_RELAY_PORT", "8080") or 8080),
        "domain": webproxy_public_hostname(),
        "bridge_url": f"https://{webproxy_public_hostname()}/" if webproxy_public_hostname() else "",
        "source": "builtin",
        "readonly": True,
        "managed_by_system": True,
        "runtime_mode": "fastapi-native-mtproxy-bridge" if webproxy_native_enabled() else "telegram-tproxy-server",
        "listener_scope": "shared-https-ingress",
        "created_at": previous.get("created_at") or datetime.now().astimezone().isoformat(),
        "updated_at": previous.get("updated_at") or datetime.now().astimezone().isoformat(),
    })
    record.setdefault("enabled", True)
    changed = record != previous
    if changed:
        inbounds[WEBPROXY_INBOUND_ID] = record
    return changed


def _webproxy_profiles_path() -> Path:
    return DATA_DIR / "webproxy" / "profiles.json"


def _write_webproxy_profiles_sync(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    content = json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n"
    temporary = path.with_name(path.name + f".{os.getpid()}.tmp")
    fd = os.open(str(temporary), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
        try:
            directory_fd = os.open(str(path.parent), os.O_DIRECTORY)
        except (AttributeError, OSError):
            directory_fd = None
        if directory_fd is not None:
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
    finally:
        if temporary.exists():
            temporary.unlink(missing_ok=True)


def _verified_webproxy_supervisor_pid(
    pid_value: str | int,
    *,
    proc_root: Path = Path("/proc"),
) -> int:
    """Verify the recorded entrypoint PID, including Docker's legitimate PID 1.

    The container starts run-container.sh as its PID 1. Rejecting PID 1 here
    makes every legacy profile reload fail even though the supervisor is alive.
    PID 1 is accepted only after its /proc cmdline proves it is our entrypoint.
    """
    try:
        supervisor_pid = int(str(pid_value).strip())
    except (TypeError, ValueError) as exc:
        raise RuntimeError("Telegram WEB Proxy supervisor PID is unavailable.") from exc
    if supervisor_pid < 1:
        raise RuntimeError("The Telegram WEB Proxy supervisor PID is invalid.")

    command_path = Path(proc_root) / str(supervisor_pid) / "cmdline"
    try:
        command_line = command_path.read_bytes()
    except OSError as exc:
        raise RuntimeError("Telegram WEB Proxy supervisor process is not available.") from exc
    if b"run-container.sh" not in command_line:
        raise RuntimeError("The recorded supervisor PID does not match the WEB Proxy container entrypoint.")
    return supervisor_pid


def _request_webproxy_supervisor_reload_sync(timeout: float = 40.0) -> None:
    """Ask the container supervisor to rotate only the relay and MTProxy children."""
    root = DATA_DIR / "webproxy"
    pid_path = root / "supervisor.pid"
    request_path = root / "reload.request"
    status_path = root / "reload.status"
    if not pid_path.exists():
        raise RuntimeError("Telegram WEB Proxy supervisor is not running in this container.")
    try:
        pid_value = pid_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise RuntimeError("Telegram WEB Proxy supervisor PID is unavailable.") from exc
    supervisor_pid = _verified_webproxy_supervisor_pid(pid_value)

    request_id = secrets.token_hex(16)
    temporary = request_path.with_name(request_path.name + f".{os.getpid()}.tmp")
    with open(temporary, "w", encoding="utf-8") as handle:
        handle.write(request_id + "\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.chmod(temporary, 0o600)
    os.replace(temporary, request_path)
    try:
        os.kill(supervisor_pid, signal.SIGUSR1)
    except OSError as exc:
        raise RuntimeError("Could not signal the Telegram WEB Proxy supervisor.") from exc

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            status = status_path.read_text(encoding="utf-8").strip().split()
        except OSError:
            status = []
        if len(status) >= 2 and status[0] == request_id:
            if status[1] == "ok":
                return
            raise RuntimeError(f"Telegram WEB Proxy reload failed ({status[1]}).")
        time.sleep(0.2)
    raise RuntimeError("Timed out while applying the Telegram WEB Proxy profile update.")


async def sync_webproxy_profile_file(*, reload_runtime: bool = False) -> bool:
    """Publish legacy profiles only when the legacy Go/MTProxy runtime is selected."""
    if webproxy_native_enabled():
        return True
    if not webproxy_runtime_configured():
        return False

    profile_path = _webproxy_profiles_path()
    async with WEBPROXY_RUNTIME_LOCK:
        try:
            old_payload = json.loads(profile_path.read_text(encoding="utf-8")) if profile_path.exists() else {}
        except (OSError, json.JSONDecodeError):
            old_payload = {}
        old_profiles = old_payload.get("profiles", []) if isinstance(old_payload, dict) else []
        bootstrap = next(
            (dict(item) for item in old_profiles
             if isinstance(item, dict) and item.get("name") == "system-bootstrap"),
            None,
        )
        if bootstrap is None:
            bootstrap = {
                "name": "system-bootstrap",
                "secret": secrets.token_hex(16),
                "backend": f"127.0.0.1:{int(os.environ.get('WEBPROXY_BACKEND_PORT', '2398') or 2398)}",
                "carrier_mode": os.environ.get("WEBPROXY_CARRIER_MODE", "websocket"),
            }

        async with WEBPROXY_ASSIGNMENTS_LOCK:
            assignments = {key: dict(value) for key, value in WEBPROXY_ASSIGNMENTS.items()}
        async with INBOUNDS_LOCK:
            service_enabled = bool((INBOUNDS.get(WEBPROXY_INBOUND_ID) or {}).get("enabled", True))
        async with LINKS_LOCK:
            links = {key: dict(value) for key, value in LINKS.items()}

        profiles = [bootstrap]
        if service_enabled:
            for user_id, assignment in sorted(assignments.items()):
                user_links = [
                    link for uid, link in links.items()
                    if str(link.get("user_group_id") or uid) == str(user_id)
                ]
                if not user_links or not any(is_link_allowed(link) for link in user_links):
                    continue
                secret = str(assignment.get("secret") or "").strip().lower()
                if not re.fullmatch(r"[0-9a-f]{32}", secret):
                    continue
                profile_name = "user-" + hashlib.sha256(str(user_id).encode("utf-8")).hexdigest()[:20]
                profiles.append({
                    "name": profile_name,
                    "secret": secret,
                    "backend": f"127.0.0.1:{int(os.environ.get('WEBPROXY_BACKEND_PORT', '2398') or 2398)}",
                    "carrier_mode": os.environ.get("WEBPROXY_CARRIER_MODE", "websocket"),
                })

        max_profiles = int(os.environ.get("WEBPROXY_MAX_PROFILES", "32") or 32)
        if max_profiles < 1 or len(profiles) > max_profiles:
            raise HTTPException(
                status_code=409,
                detail=f"Telegram Web Proxy capacity reached ({max_profiles} profiles including the internal bootstrap profile).",
            )
        names = [str(item.get("name") or "") for item in profiles]
        secrets_list = [str(item.get("secret") or "") for item in profiles]
        if len(set(names)) != len(names) or len(set(secrets_list)) != len(secrets_list):
            raise RuntimeError("Telegram WEB Proxy profile names and secrets must be unique.")
        payload = {"profiles": profiles}
        current_text = ""
        try:
            current_text = profile_path.read_text(encoding="utf-8")
        except OSError:
            pass
        desired_text = json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n"
        changed = current_text != desired_text
        if changed:
            await asyncio.to_thread(_write_webproxy_profiles_sync, profile_path, payload)

        # A failed reload leaves profiles.json updated but the runtime on the
        # previous secret set. Remember that divergence and retry even when the
        # next request produces byte-for-byte identical JSON.
        global WEBPROXY_RUNTIME_DIRTY
        needs_reload = bool(reload_runtime and (changed or WEBPROXY_RUNTIME_DIRTY))
        if needs_reload:
            try:
                await asyncio.to_thread(_request_webproxy_supervisor_reload_sync)
            except Exception:
                WEBPROXY_RUNTIME_DIRTY = True
                raise
            else:
                WEBPROXY_RUNTIME_DIRTY = False
        return True


async def webproxy_runtime_ready() -> bool:
    if not webproxy_runtime_configured():
        return False
    if webproxy_native_enabled():
        try:
            _webproxy_signing_key()
            _webproxy_backend_secret_bytes()
            if http_client is None:
                return False
            stats_port = int(os.environ.get("WEBPROXY_STATS_PORT", "8888") or 8888)
            response = await http_client.get(
                f"http://127.0.0.1:{stats_port}/stats", timeout=2.0
            )
            if response.status_code != 200:
                return False

            # MTProxy's HTTP stats listener can be healthy while its actual
            # client-facing TCP listener is absent. Check the exact loopback
            # backend that Native Relay will dial before advertising readiness.
            backend_port = int(os.environ.get("WEBPROXY_BACKEND_PORT", "2398") or 2398)
            if not 1 <= backend_port <= 65535:
                return False
            _reader, writer = await asyncio.wait_for(
                asyncio.open_connection("127.0.0.1", backend_port),
                timeout=2.0,
            )
            writer.close()
            try:
                await writer.wait_closed()
            except OSError:
                pass
            return True
        except Exception:
            return False
    if http_client is None:
        return False
    admin_port = int(os.environ.get("WEBPROXY_ADMIN_PORT", "8081") or 8081)
    try:
        response = await http_client.get(f"http://127.0.0.1:{admin_port}/readyz", timeout=2.0)
        return response.status_code == 200
    except Exception:
        return False


async def _set_user_webproxy_assignment(user_id: str, assigned: bool) -> None:
    user_id = str(user_id or "").strip()
    if not user_id:
        raise HTTPException(status_code=400, detail="Invalid User ID.")
    async with LINKS_LOCK:
        user_links = [
            dict(link) for uid, link in LINKS.items()
            if str(link.get("user_group_id") or uid) == user_id
        ]
    if not user_links:
        raise HTTPException(status_code=404, detail="User not found.")
    if assigned:
        if not any(is_link_allowed(link) for link in user_links):
            raise HTTPException(status_code=403, detail="This User account is inactive or expired.")
        async with INBOUNDS_LOCK:
            inbound = dict(INBOUNDS.get(WEBPROXY_INBOUND_ID) or {})
        if not inbound or not bool(inbound.get("enabled", True)):
            raise HTTPException(status_code=409, detail="Telegram Web Proxy Inbound is disabled.")
        if not webproxy_runtime_configured() or not await webproxy_runtime_ready():
            raise HTTPException(status_code=503, detail="Telegram Web Proxy relay is not configured or ready.")
    async with WEBPROXY_MUTATION_LOCK:
        async with WEBPROXY_ASSIGNMENTS_LOCK:
            original_assignment = dict(WEBPROXY_ASSIGNMENTS.get(user_id) or {})
            if assigned:
                if original_assignment.get("secret") and not WEBPROXY_RUNTIME_DIRTY:
                    return
                next_assignment = original_assignment or {
                    "secret": secrets.token_hex(16),
                    "label": str(user_links[0].get("label") or "User")[:60],
                    "assigned_at": datetime.now().astimezone().isoformat(),
                }
                WEBPROXY_ASSIGNMENTS[user_id] = next_assignment
            else:
                if not original_assignment and not WEBPROXY_RUNTIME_DIRTY:
                    return
                WEBPROXY_ASSIGNMENTS.pop(user_id, None)

        try:
            # Apply the profile set first; persist the assignment only after
            # both the Relay and MTProxy children acknowledge the reload.
            await sync_webproxy_profile_file(reload_runtime=True)
            await save_state()
            if webproxy_native_enabled() and not assigned:
                await _drop_native_webproxy_user(user_id, "webproxy_unassigned")
        except Exception as exc:
            # Restore the actual pre-operation state. Keep this snapshot
            # separate from the newly generated assignment so failed creates
            # cannot leave an invisible/orphaned Web Proxy assignment behind.
            async with WEBPROXY_ASSIGNMENTS_LOCK:
                if original_assignment:
                    WEBPROXY_ASSIGNMENTS[user_id] = original_assignment
                else:
                    WEBPROXY_ASSIGNMENTS.pop(user_id, None)
            try:
                # Restore durable state and the previous runtime profile set.
                await save_state()
            except Exception:
                logger.exception("Could not persist the Telegram WEB Proxy assignment rollback.")
            try:
                # The profile file may already contain the failed desired
                # state. WEBPROXY_RUNTIME_DIRTY forces a real runtime reload
                # even if the restored file now compares equal on a retry.
                await sync_webproxy_profile_file(reload_runtime=True)
            except Exception:
                logger.exception("Could not restore Telegram WEB Proxy profiles after a failed update.")
            raise HTTPException(status_code=503, detail=str(exc)) from exc


def build_webproxy_link(hostname: str, secret: str) -> str:
    query = urlencode({"server": hostname, "secret": secret})
    return f"https://t.me/webproxy?{query}"


async def _sync_xray_link(uid: str) -> None:
    """Mirror one panel link into Xray without making panel writes fail on API errors."""
    manager = XRAY_MANAGER
    if manager is None:
        return
    async with LINKS_LOCK:
        link = dict(LINKS[uid]) if uid in LINKS else None
    try:
        await manager.sync_user(uid, link)
    except Exception:
        logger.exception("Xray user synchronization failed for config %s", uid[:8])

# ── In-memory state ───────────────────────────────────────────────────────────
connections: dict = {}
stats = {
    "total_bytes": 0,
    "total_requests": 0,
    "total_errors": 0,
    "start_time": time.time(),
}
class ErrorLog:
    """
    Grouped error store (drop-in for the old deque: .append(dict), iteration, len).
    Identical errors (after normalising ids / IPs / numbers) are merged into one
    entry with a counter, first_time and last time, instead of flooding the list.
    """
    def __init__(self, maxlen: int = 150):
        self._items: deque = deque(maxlen=maxlen)
        self._index: dict = {}
        self._seq = 0

    def append(self, item: dict) -> None:
        try:
            msg = str(item.get("error", ""))[:600]
            src = str(item.get("type") or item.get("source") or "app")
            level = str(item.get("level") or "error")
            now = datetime.now().isoformat()
            key = (src, normalize_log_text(msg))
            ent = self._index.get(key)
            if ent is not None and ent in self._items:
                ent["count"] += 1
                ent["time"] = now
                ent["error"] = msg          # keep the most recent raw text
                if level == "error":
                    ent["level"] = "error"
                self._items.remove(ent)
                self._items.append(ent)
                return
            self._seq += 1
            ent = {
                "id": self._seq, "error": msg, "type": src, "level": level,
                "url": item.get("url"), "count": 1, "first_time": now, "time": now,
            }
            self._items.append(ent)
            self._index[key] = ent
            if len(self._index) > 600:       # drop index rows whose entry was evicted
                self._index = {k: v for k, v in self._index.items() if v in self._items}
        except Exception:
            pass

    def clear(self) -> None:
        self._items.clear()
        self._index.clear()

    def __iter__(self):
        return iter(list(self._items))

    def __len__(self):
        return len(self._items)

error_logs = ErrorLog()
activity_logs: deque = deque(maxlen=500)
_activity_index: dict = {}
_activity_seq = 0
ACTIVITY_DEDUPE_WINDOW = 600            # seconds: identical events are merged
CONNECTION_LOG_COOLDOWN = 6 * 3600      # seconds: one "connected" entry per IP+config

class _PanelErrorHandler(logging.Handler):
    """Mirror real WARNING/ERROR records of the app into the panel's Errors tab."""
    def emit(self, record: logging.LogRecord) -> None:
        try:
            if record.levelno < logging.WARNING:
                return
            src = record.name.split(".")[-1].lower()
            src = "app" if src == "omidiran_panel" else src
            error_logs.append({
                "error": record.getMessage(),
                "type": src,
                "level": "error" if record.levelno >= logging.ERROR else "warn",
            })
        except Exception:
            pass

def _install_panel_error_handler() -> None:
    lg = logging.getLogger("OMIDIRAN_PANEL")
    for h in [h for h in lg.handlers if isinstance(h, _PanelErrorHandler)]:
        lg.removeHandler(h)
    lg.addHandler(_PanelErrorHandler(level=logging.WARNING))

_install_panel_error_handler()
hourly_traffic: dict = defaultdict(int)
http_client: httpx.AsyncClient | None = None
LINKS: dict = {}
LINKS_LOCK = asyncio.Lock()
INBOUNDS: dict[str, dict] = {}
INBOUNDS_LOCK = asyncio.Lock()
INBOUND_ASSIGN_LOCK = asyncio.Lock()
WEBPROXY_INBOUND_ID = "builtin-telegram-webproxy"
WEBPROXY_ASSIGNMENTS: dict[str, dict] = {}
WEBPROXY_ASSIGNMENTS_LOCK = asyncio.Lock()
WEBPROXY_RUNTIME_LOCK = asyncio.Lock()
WEBPROXY_MUTATION_LOCK = asyncio.Lock()
# True when profiles.json is newer than the running relay/MTProxy processes.
WEBPROXY_RUNTIME_DIRTY = False
NATIVE_TWP_REGISTRY = None
NATIVE_TWP_SWEEPER_TASK: asyncio.Task | None = None
NATIVE_TWP_CONNECTIONS: dict[str, str] = {}
NATIVE_TWP_IP_LOCK = asyncio.Lock()
SUBS: dict = {}
SUBS_LOCK = asyncio.Lock()

# ── Telegram bot config (managed from the panel) ──────────────────
TELEGRAM = {
    "bot_token": os.environ.get("TELEGRAM_BOT_TOKEN", "").strip(),
    "admin_ids": os.environ.get("TELEGRAM_ADMIN_IDS", "").strip(),
    "enabled": bool(os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()),
}

# Supported protocols for each config
PROTOCOLS = (
    "vless-ws", "vless-xhttp-packet-up", "vless-xhttp-stream-up",
    "vmess-ws", "vmess-xhttp-packet-up", "vmess-xhttp-stream-up",
    "trojan-ws", "trojan-xhttp-packet-up", "trojan-xhttp-stream-up",
    "shadowsocks-ws",
)
DEFAULT_PROTOCOL = "vless-ws"

# Compatibility aliases for old saved links. Older builds used the transport
# name by itself for VLESS/XHTTP. We normalize those values to the explicit
# protocol+transport form during state load.
_PROTOCOL_ALIASES = {
    "xhttp-packet-up": "vless-xhttp-packet-up",
    "xhttp-stream-up": "vless-xhttp-stream-up",
    "xhttp-stream-one": "vless-xhttp-stream-up",
}

def normalize_protocol(value: str | None) -> str:
    p = str(value or DEFAULT_PROTOCOL).strip().lower()
    p = _PROTOCOL_ALIASES.get(p, p)
    return p if p in PROTOCOLS else DEFAULT_PROTOCOL

def split_protocol(protocol: str | None) -> tuple[str, str]:
    p = normalize_protocol(protocol)
    for family in ("vless", "vmess", "trojan", "shadowsocks"):
        if p == f"{family}-ws":
            return family, "ws"
        prefix = f"{family}-xhttp-"
        if p.startswith(prefix):
            return family, p[len(prefix):]
    return "vless", "ws"

def protocol_label(protocol: str | None) -> str:
    family, transport = split_protocol(protocol)
    fam = {"vless":"VLESS", "vmess":"VMess", "trojan":"Trojan", "shadowsocks":"Shadowsocks"}.get(family, family.upper())
    tr = "WebSocket" if transport == "ws" else f"XHTTP · {transport}"
    return f"{fam} · {tr}"

# Selectable uTLS fingerprints for each config
FINGERPRINTS = ("chrome", "firefox", "safari", "ios", "android", "edge", "360", "qq", "random", "randomized")
DEFAULT_FINGERPRINT = "chrome"

# Default ALPN by transport when no manual value is supplied
DEFAULT_ALPN_BY_PROTOCOL = {
    "vless-ws": "http/1.1",
    "vless-xhttp-packet-up": "h2,http/1.1",
    "vless-xhttp-stream-up": "h2,http/1.1",
    "vmess-ws": "http/1.1",
    "vmess-xhttp-packet-up": "h2,http/1.1",
    "vmess-xhttp-stream-up": "h2,http/1.1",
    "trojan-ws": "http/1.1",
    "shadowsocks-ws": "http/1.1",
    "trojan-xhttp-packet-up": "h2,http/1.1",
    "trojan-xhttp-stream-up": "h2,http/1.1",
}
DEFAULT_PORT = 443
MIN_PORT, MAX_PORT = 1, 65535

SUPPORT_URL = os.environ.get("SUPPORT_URL", "https://t.me/omid_gamingORG").strip()


# Speed limit (0 = unlimited); internal storage uses bytes per second
DEFAULT_SPEED_LIMIT = 0

def log_activity(kind: str, message: str, level: str = "info", *,
                 key=None, window: float | None = None, meta: dict | None = None):
    """
    Record a panel activity event.
    Identical events (same key, default = kind+level+message) inside `window`
    seconds are merged: the existing entry gets count+1 and a fresh timestamp
    instead of adding another line.
    """
    global _activity_seq
    now = datetime.now()
    iso = now.isoformat()
    win = ACTIVITY_DEDUPE_WINDOW if window is None else window
    k = key if key is not None else (kind, level, message)

    hit = _activity_index.get(k)
    if hit is not None and win > 0:
        ent, ts = hit
        if (now.timestamp() - ts) <= win and ent in activity_logs:
            ent["count"] += 1
            ent["time"] = iso
            ent["message"] = message
            activity_logs.remove(ent)
            activity_logs.append(ent)
            _activity_index[k] = (ent, now.timestamp())
            return

    _activity_seq += 1
    ent = {
        "id": _activity_seq, "kind": kind, "level": level, "message": message,
        "time": iso, "first_time": iso, "count": 1,
    }
    if meta:
        ent["meta"] = meta
    activity_logs.append(ent)
    _activity_index[k] = (ent, now.timestamp())
    if len(_activity_index) > 1500:
        for kk in [kk for kk, (e, _t) in _activity_index.items() if e not in activity_logs][:800]:
            _activity_index.pop(kk, None)

def log_connection(uid: str, label: str, ip: str, *, rejected: bool = False):
    """
    Connection events are very repetitive (every reconnect of every client).
    One entry per IP+config is kept and its counter is incremented instead.
    """
    if rejected:
        log_activity(
            "connection",
            f"اتصال {ip} به کانفیگ «{label}» رد شد (محدودیت تعداد آی‌پی)", "warn",
            key=("conn-rej", uid, ip), window=600, meta={"ip": ip, "label": label},
        )
    else:
        log_activity(
            "connection",
            f"اتصال جدید از {ip} (کانفیگ {label})", "info",
            key=("conn", uid, ip), window=CONNECTION_LOG_COOLDOWN, meta={"ip": ip, "label": label},
        )

# ── Auth ──────────────────────────────────────────────────────────────────────
SESSION_COOKIE = "gateway_session"
SESSION_TTL = 60 * 60 * 24 * 365

def hash_password(pw: str) -> str:
    return hashlib.sha256(f"{pw}{CONFIG['secret']}".encode()).hexdigest()

ADMIN_USERNAME_DEFAULT = os.environ.get("ADMIN_USERNAME", "omid").strip() or "omid"
ADMIN_PASSWORD_DEFAULT = os.environ.get("ADMIN_PASSWORD", "omid")
AUTH = {
    "username": ADMIN_USERNAME_DEFAULT,
    "password_hash": hash_password(ADMIN_PASSWORD_DEFAULT),
}
AUTH_LOCK = asyncio.Lock()
def _session_b64encode(value: bytes) -> str:
    """URL-safe base64 without padding, suitable for a cookie token."""
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _session_b64decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _session_auth_fingerprint() -> str:
    """Bind sessions to the current credentials so password changes invalidate old cookies."""
    material = f"{AUTH['username']}\0{AUTH['password_hash']}".encode("utf-8")
    return hashlib.sha256(material).hexdigest()


async def create_session() -> str:
    """Create a stateless, signed session cookie.

    Unlike an in-memory session dictionary, this token can be verified by any
    Vercel Function instance as long as SECRET_KEY and credentials are the same.
    """
    payload = {
        "v": 1,
        "exp": int(time.time()) + SESSION_TTL,
        "nonce": secrets.token_urlsafe(18),
        "auth": _session_auth_fingerprint(),
    }
    encoded = _session_b64encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signature = hmac.new(CONFIG["secret"].encode("utf-8"), encoded.encode("ascii"), hashlib.sha256).digest()
    return f"{encoded}.{_session_b64encode(signature)}"


async def is_valid_session(token: str | None) -> bool:
    """Verify the session locally without relying on per-instance RAM or disk."""
    if not token or token.count(".") != 1:
        return False
    encoded, supplied_sig = token.split(".", 1)
    try:
        signature = hmac.new(CONFIG["secret"].encode("utf-8"), encoded.encode("ascii"), hashlib.sha256).digest()
        if not hmac.compare_digest(_session_b64encode(signature), supplied_sig):
            return False
        payload = json.loads(_session_b64decode(encoded).decode("utf-8"))
        if not isinstance(payload, dict) or payload.get("v") != 1:
            return False
        if int(payload.get("exp", 0)) < int(time.time()):
            return False
        if not hmac.compare_digest(str(payload.get("auth", "")), _session_auth_fingerprint()):
            return False
        return bool(payload.get("nonce"))
    except (ValueError, TypeError, UnicodeError, json.JSONDecodeError, base64.binascii.Error):
        return False


async def destroy_session(token: str | None):
    # Stateless cookies cannot be revoked in server-side memory. Logout clears the
    # browser cookie; credential changes invalidate every prior token via fingerprint.
    return None

async def require_auth(request: Request):
    token = request.cookies.get(SESSION_COOKIE)
    if not await is_valid_session(token):
        raise HTTPException(status_code=401, detail="unauthorized")
    return token

# ── Helpers ───────────────────────────────────────────────────────────────────
def get_host(request: Request | None = None) -> str:
    """Resolve the canonical public host before considering ingress request headers.

    Managed hosting ingress may replace Host/X-Forwarded-Host with an internal
    node hostname. PUBLIC_HOSTNAME is set by the container entrypoint and is
    authoritative for subscriptions and all generated Xray configuration links.
    """
    canonical = configured_public_host()
    if canonical:
        CONFIG["host"] = canonical
        return canonical
    if request is not None:
        h = request.headers.get("x-forwarded-host") or request.headers.get("host")
        if h:
            h = h.split(",")[0].strip().split(":")[0]
            CONFIG["host"] = h
            return h
    return CONFIG["host"]

def get_scheme(request: Request | None = None) -> str:
    """Resolve the real request scheme (http/https), including proxy headers."""
    if request is not None:
        proto = request.headers.get("x-forwarded-proto") or request.url.scheme
        if proto:
            return proto.split(",")[0].strip()
    return "https"  # Production fallback

def get_public_origin(request: Request | None = None) -> str:
    """Return the browser-visible origin using the canonical host when available."""
    scheme = get_scheme(request)
    canonical = configured_public_host()
    if canonical:
        return f"{scheme}://{canonical}"
    if request is not None:
        forwarded_host = request.headers.get("x-forwarded-host")
        raw_host = forwarded_host or request.headers.get("host")
        if raw_host:
            host = raw_host.split(",", 1)[0].strip()
        else:
            host = get_host(request)
    else:
        host = get_host()
    return f"{scheme}://{host}"

def generate_uuid() -> str:
    h = secrets.token_hex(16)
    return f"{h[:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:32]}"


def normalize_client_uuid(value: str) -> str:
    """Accept an Xray custom ID (1-30 UTF-8 bytes) or a standard UUID."""
    raw = str(value or "").strip()
    if not raw:
        return ""
    if re.fullmatch(r"[0-9a-fA-F]{32}", raw):
        compact = raw.lower()
        return f"{compact[:8]}-{compact[8:12]}-{compact[12:16]}-{compact[16:20]}-{compact[20:32]}"
    if re.fullmatch(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", raw):
        return raw.lower()
    if re.search(r"[\x00-\x1f\x7f]", raw):
        raise ValueError("Client ID cannot contain control characters.")
    try:
        byte_length = len(raw.encode("utf-8"))
    except UnicodeEncodeError as exc:
        raise ValueError("Client ID must be valid UTF-8 text.") from exc
    if not 1 <= byte_length <= 30:
        raise ValueError("Custom Client ID must contain between 1 and 30 UTF-8 bytes, or be a valid UUID.")
    return raw


def _profile_client_credential(profile_id: str, link: dict) -> str:
    if link.get("client_uuid"):
        return str(link["client_uuid"]).strip()
    family, _transport = split_protocol(link.get("protocol"))
    if family == "trojan":
        return str(link.get("password") or profile_id).strip()
    if family == "shadowsocks":
        return str(link.get("ss_password") or profile_id).strip()
    return str(profile_id).strip()


def _client_uuid_conflicts(
    client_uuid: str,
    inbound_ids: set[str],
    ignore_user_group: str | None = None,
) -> bool:
    """UUIDs must be unique inside each Inbound; one User may reuse its UUID across Inbounds."""
    candidate = str(client_uuid or "").strip().casefold()
    if not candidate:
        return False
    for profile_id, link in LINKS.items():
        if str(link.get("inbound_id") or "") not in inbound_ids:
            continue
        group_id = str(link.get("user_group_id") or profile_id)
        if ignore_user_group and group_id == ignore_user_group:
            continue
        if _profile_client_credential(profile_id, link).casefold() == candidate:
            return True
    return False


def now_ir() -> datetime:
    return datetime.now(IRAN_TZ)

def generate_vless_link(
    uuid: str,
    host: str,
    remark: str = "Gateway",
    protocol: str = DEFAULT_PROTOCOL,
    fingerprint: str | None = None,
    alpn: str | None = None,
    port: int | None = None,
    relay_id: str | None = None,
) -> str:
    """Generate a VLESS share-link using client UUID while keeping relay path profile-specific."""
    protocol = normalize_protocol(protocol)
    family, transport = split_protocol(protocol)
    if family != "vless":
        protocol = "vless-ws"
        family, transport = "vless", "ws"

    fp = (fingerprint or DEFAULT_FINGERPRINT).strip() or DEFAULT_FINGERPRINT
    if fp not in FINGERPRINTS:
        fp = DEFAULT_FINGERPRINT
    alpn_val = (alpn or "").strip() or DEFAULT_ALPN_BY_PROTOCOL.get(protocol, "http/1.1")
    port_val = port or DEFAULT_PORT
    if not (MIN_PORT <= port_val <= MAX_PORT):
        port_val = DEFAULT_PORT

    path_id = str(relay_id or uuid)
    if transport == "ws":
        path = f"/ws/{path_id}"
        params = {
            "encryption": "none",
            "security": "tls",
            "type": "ws",
            "host": host,
            "path": path,
            "sni": host,
            "fp": fp,
            "alpn": alpn_val,
        }
    else:
        path = f"/xhttp-siz10/{transport}/{path_id}"
        params = {
            "encryption": "none",
            "security": "tls",
            "type": "xhttp",
            "mode": transport,
            "host": host,
            "path": path,
            "sni": host,
            "fp": fp,
            "alpn": alpn_val,
        }
    query = "&".join(f"{k}={quote(str(v))}" for k, v in params.items())
    return f"vless://{quote(str(uuid), safe='')}@{host}:{port_val}?{query}#{quote(remark)}"

def build_vless_remark(
    link: dict,
    *,
    include_usage: bool = True,
    usage_bytes: int | None = None,
    limit_bytes: int | None = None,
    expires_at: str | None = None,
    name_override: str | None = None,
) -> str:
    """Build a client-visible name, optionally using the fixed Inbound remark."""
    name = str(name_override or link.get("label") or "Config").strip() or "Config"
    if not include_usage:
        return name

    used = max(0, int(link.get("used_bytes", 0) if usage_bytes is None else usage_bytes))
    total = max(0, int(link.get("limit_bytes", 0) if limit_bytes is None else limit_bytes))
    traffic_total = fmt_bytes(total) if total > 0 else "UNLIMITED"

    expiry_value = expires_at if expires_at is not None else link.get("expires_at")
    if expiry_value:
        try:
            exp_dt = datetime.fromisoformat(str(expiry_value))
            remaining_seconds = (exp_dt - datetime.now()).total_seconds()
            days_left = max(0, int((remaining_seconds + 86399) // 86400))
        except (TypeError, ValueError):
            days_left = "?"
    else:
        days_left = "∞"

    return f"{name} | 📊{fmt_bytes(used)}/{traffic_total} | ⏳{days_left}D"

def generate_trojan_password(length: int = 32) -> str:
    """Generate a URL-safe Trojan password for a newly-created config."""
    alphabet = string.ascii_letters + string.digits + "-_"
    return "".join(secrets.choice(alphabet) for _ in range(max(16, int(length))))


def generate_trojan_link(
    password: str,
    host: str,
    remark: str = "Gateway",
    uuid: str | None = None,
    port: int | None = None,
    fingerprint: str | None = None,
    alpn: str | None = None,
    protocol: str = "trojan-ws",
) -> str:
    """Generate Trojan share-link for WebSocket or XHTTP."""
    protocol = normalize_protocol(protocol)
    family, transport = split_protocol(protocol)
    if family != "trojan":
        protocol = "trojan-ws"
        transport = "ws"

    port_val = port or DEFAULT_PORT
    if not (MIN_PORT <= port_val <= MAX_PORT):
        port_val = DEFAULT_PORT
    fp = (fingerprint or DEFAULT_FINGERPRINT).strip() or DEFAULT_FINGERPRINT
    if fp not in FINGERPRINTS:
        fp = DEFAULT_FINGERPRINT
    alpn_val = (alpn or "").strip() or DEFAULT_ALPN_BY_PROTOCOL.get(protocol, "http/1.1")
    path = f"/trojan/{uuid}" if transport == "ws" and uuid else ("/trojan" if transport == "ws" else f"/xhttp-siz10/{transport}/{uuid}")

    params = {
        "security": "tls",
        "type": "ws" if transport == "ws" else "xhttp",
        "host": host,
        "path": path,
        "sni": host,
        "fp": fp,
        "alpn": alpn_val,
    }
    if transport != "ws":
        params["mode"] = transport
    query = "&".join(f"{k}={quote(str(v))}" for k, v in params.items())
    return f"trojan://{quote(password)}@{host}:{port_val}?{query}#{quote(remark)}"


def generate_shadowsocks_link(
    password: str,
    host: str,
    remark: str = "Gateway",
    port: int = DEFAULT_PORT,
    uid: str = "",
) -> str:
    """Generate a client-importable SIP002 Shadowsocks URI for v2ray-plugin.

    Keep the plugin options explicit so v2rayN and compatible clients import
    the WebSocket host, path, TLS and disabled-mux settings from the URI.
    The public WebSocket path is also registered by the panel below.
    """
    method = "aes-256-gcm"
    port_val = int(port or DEFAULT_PORT)
    if not (MIN_PORT <= port_val <= MAX_PORT):
        port_val = DEFAULT_PORT
    userinfo = base64.b64encode(f"{method}:{password}".encode("utf-8")).decode("ascii").rstrip("=")
    path = f"/ws/shadowsocks/{uid}" if uid else "/ws/shadowsocks"
    plugin = f"v2ray-plugin;mode=websocket;host={host};path={path};tls;mux=0"
    return (
        f"ss://{userinfo}@{host}:{port_val}"
        f"?plugin={quote(plugin, safe='')}#{quote(remark)}"
    )


def generate_vmess_link(
    uuid: str,
    host: str,
    remark: str = "Gateway",
    port: int | None = None,
    fingerprint: str | None = None,
    alpn: str | None = None,
    protocol: str = "vmess-ws",
    relay_id: str | None = None,
) -> str:
    """Generate a VMess share-link using client UUID and a profile-specific relay path."""
    protocol = normalize_protocol(protocol)
    family, transport = split_protocol(protocol)
    if family != "vmess":
        protocol = "vmess-ws"
        transport = "ws"

    port_val = port or DEFAULT_PORT
    if not (MIN_PORT <= port_val <= MAX_PORT):
        port_val = DEFAULT_PORT
    fp = (fingerprint or DEFAULT_FINGERPRINT).strip() or DEFAULT_FINGERPRINT
    if fp not in FINGERPRINTS:
        fp = DEFAULT_FINGERPRINT
    alpn_val = (alpn or "").strip() or DEFAULT_ALPN_BY_PROTOCOL.get(protocol, "http/1.1")
    is_xhttp = transport != "ws"

    # VMess XHTTP clients expect the mode value itself to be exactly
    # "packet-up" or "stream-up".  Be defensive here so an accidental
    # transport value like "xhttp-packet-up" can never produce a blank or
    # invalid mode in the exported VMess JSON.
    vmess_mode = transport
    if vmess_mode.startswith("xhttp-"):
        vmess_mode = vmess_mode[len("xhttp-"):]
    if vmess_mode not in ("packet-up", "stream-up"):
        vmess_mode = ""

    path_id = str(relay_id or uuid)
    if is_xhttp:
        # v2rayNG's current VMess standard-URI parser maps:
        #   type=xhttp -> network=xhttp
        #   mode=packet-up|stream-up -> xhttpMode
        #   path/host -> the XHTTP transport settings
        # A Base64 VMess JSON only fills `headerType` from `type` and does
        # not populate xhttpMode, so XHTTP imports can lose the selected mode.
        # Generate the standard URI for XHTTP to preserve the mode on Android.
        params = {
            "type": "xhttp",
            "mode": vmess_mode,
            "host": host,
            "path": f"/xhttp-siz10/{vmess_mode}/{path_id}",
            "security": "tls",
            "sni": host,
            "fp": fp,
            "alpn": alpn_val,
            "insecure": "0",
        }
        query = "&".join(f"{k}={quote(str(v))}" for k, v in params.items())
        return f"vmess://{quote(uuid)}@{host}:{port_val}?{query}#{quote(remark)}"

    # Keep the existing Base64 JSON form for VMess WebSocket to avoid
    # changing the already-established WS export format.
    vmess_config = {
        "v": "2",
        "ps": remark,
        "add": host,
        "port": str(port_val),
        "id": uuid,
        "aid": "0",
        "scy": "auto",
        "net": "ws",
        "type": "none",
        "host": host,
        "path": f"/vmess/{path_id}",
        "tls": "tls",
        "sni": host,
        "alpn": alpn_val,
        "fp": fp,
        "insecure": "0",
        "vcn": "",
        "pcs": "",
    }
    json_bytes = json.dumps(
        vmess_config,
        ensure_ascii=False,
        indent=2,
        separators=(",", ": "),
    ).encode("utf-8")
    return f"vmess://{base64.b64encode(json_bytes).decode('utf-8')}"

def vless_link_for_link(
    link: dict,
    uid: str,
    host: str,
    *,
    include_usage: bool = True,
    usage_bytes: int | None = None,
    limit_bytes: int | None = None,
    expires_at: str | None = None,
    remark_override: str | None = None,
) -> str:
    """Return the correct share link for all supported protocols and transports."""
    proto = normalize_protocol(link.get("protocol", DEFAULT_PROTOCOL))
    family, _transport = split_protocol(proto)
    remark = build_vless_remark(
        link,
        include_usage=include_usage,
        usage_bytes=usage_bytes,
        limit_bytes=limit_bytes,
        expires_at=expires_at,
        name_override=remark_override,
    )
    client_uuid = str(link.get("client_uuid") or uid).strip()

    if family == "shadowsocks":
        return generate_shadowsocks_link(
            password=(link.get("ss_password") or "").strip(),
            host=host,
            remark=remark,
            port=link.get("port") or DEFAULT_PORT,
            uid=uid,
        )

    if family == "vmess":
        return generate_vmess_link(
            client_uuid, host, remark=remark, relay_id=uid,
            port=link.get("port"),
            fingerprint=link.get("fingerprint"),
            alpn=link.get("alpn"),
            protocol=proto,
        )

    if family == "trojan":
        password = (link.get("password") or uid).strip()
        return generate_trojan_link(
            password=password, host=host, remark=remark, uuid=uid,
            port=link.get("port"),
            fingerprint=link.get("fingerprint"),
            alpn=link.get("alpn"),
            protocol=proto,
        )

    return generate_vless_link(
        client_uuid, host, remark=remark, protocol=proto, relay_id=uid,
        fingerprint=link.get("fingerprint"),
        alpn=link.get("alpn"),
        port=link.get("port"),
    )

def uptime() -> str:
    secs = int(time.time() - stats["start_time"])
    h, m, s = secs // 3600, (secs % 3600) // 60, secs % 60
    return f"{h:02d}:{m:02d}:{s:02d}"

def parse_size_to_bytes(value: float, unit: str) -> int:
    unit = unit.upper()
    if unit == "GB": return int(value * 1024 ** 3)
    if unit == "MB": return int(value * 1024 ** 2)
    if unit == "KB": return int(value * 1024)
    return int(value)

def parse_speed_to_bytes(value: float, unit: str) -> int:
    """Convert a speed limit to bytes per second."""
    if value <= 0:
        return 0
    unit = (unit or "MBIT").upper()
    if unit == "MBIT":
        return int(value * 1024 * 1024 / 8)
    if unit == "KB":
        return int(value * 1024)
    if unit == "MB":
        return int(value * 1024 * 1024)
    return int(value)

def is_link_expired(link: dict) -> bool:
    exp = link.get("expires_at")
    if not exp:
        return False
    try:
        return datetime.now() > datetime.fromisoformat(exp)
    except Exception:
        return False

def logical_user_profile_ids(link: dict | None, fallback_uuid: str | None = None) -> set[str]:
    if not link:
        return set()
    group_id = str(link.get("user_group_id") or "")
    if not group_id:
        return {str(fallback_uuid)} if fallback_uuid else set()
    return {
        str(uid) for uid, profile in LINKS.items()
        if str(profile.get("user_group_id") or "") == group_id
    }


def logical_user_used_bytes(link: dict | None) -> int:
    """Aggregate traffic across all Inbound profiles belonging to one logical User."""
    if not link:
        return 0
    profile_ids = logical_user_profile_ids(link)
    if not profile_ids:
        try:
            return max(0, int(link.get("used_bytes", 0) or 0))
        except (TypeError, ValueError):
            return 0
    total = 0
    for uid in profile_ids:
        try:
            total += max(0, int(LINKS[uid].get("used_bytes", 0) or 0))
        except (KeyError, TypeError, ValueError):
            continue
    return total


def is_link_allowed(link: dict | None) -> bool:
    if link is None:
        return False
    inbound_id = str(link.get("inbound_id") or "")
    inbound = INBOUNDS.get(inbound_id) if inbound_id else None
    if inbound is not None and not inbound.get("enabled", True):
        return False
    if not link.get("active", True):
        return False
    if is_link_expired(link):
        return False
    try:
        limit_bytes = int(link.get("limit_bytes", 0) or 0)
    except (TypeError, ValueError):
        return False
    if limit_bytes > 0 and logical_user_used_bytes(link) >= limit_bytes:
        return False
    return True

def fmt_bytes(b: int) -> str:
    if b < 1024: return f"{b} B"
    if b < 1024**2: return f"{b/1024:.1f} KB"
    if b < 1024**3: return f"{b/1024**2:.2f} MB"
    return f"{b/1024**3:.2f} GB"


def build_socks5_status_link(profile: dict) -> str:
    """Build a display-only SOCKS5 entry carrying the logical User's account status.

    The visible account name comes from the Users page Username field, never from
    the internal Xray Client ID. This loopback endpoint is metadata-only: no SOCKS
    listener is created by the panel, so clients must not treat it as a working proxy.
    """
    username = str(profile.get("label") or "User").strip() or "User"
    used = logical_user_used_bytes(profile)
    total = max(0, int(profile.get("limit_bytes", 0) or 0))
    if total > 0:
        volume_status = f"{fmt_bytes(used)}/{fmt_bytes(total)}"
    else:
        volume_status = f"{fmt_bytes(used)}/UNLIMITED"

    expiry_value = profile.get("expires_at")
    if expiry_value:
        try:
            exp_dt = datetime.fromisoformat(str(expiry_value))
            remaining_seconds = (exp_dt - datetime.now()).total_seconds()
            days_left = max(0, int((remaining_seconds + 86399) // 86400))
        except (TypeError, ValueError):
            days_left = "?"
    else:
        days_left = "∞"

    remark = f"{username} | 📊{volume_status} | ⏳{days_left}D"
    return f"socks5://127.0.0.1:1080#{quote(remark, safe='')}"


def subscription_link_lines(profiles: list[tuple[str, dict]], host: str) -> list[str]:
    """Build per-User metadata SOCKS5 entry followed by that User's real Inbound links.

    Each logical User receives one display-only loopback SOCKS5 entry containing
    the account Username, consumed traffic out of total quota, and remaining days. Actual protocol links are named
    after their Inbound remarks (not the User label).
    """
    inbound_order = {inbound_id: index for index, inbound_id in enumerate(BUILTIN_INBOUND_IDS)}
    user_groups: dict[str, list[tuple[int, str, dict]]] = {}
    for original_index, (profile_id, profile) in enumerate(profiles):
        group_id = str(profile.get("user_group_id") or profile_id)
        user_groups.setdefault(group_id, []).append((original_index, profile_id, profile))

    lines: list[str] = []
    for grouped_profiles in user_groups.values():
        ordered = sorted(
            grouped_profiles,
            key=lambda item: (
                inbound_order.get(str(item[2].get("inbound_id") or ""), len(inbound_order)),
                item[0],
            ),
        )
        status_profile_id, status_profile = ordered[0][1], ordered[0][2]
        lines.append(build_socks5_status_link(status_profile))

        for _original_index, profile_id, profile in ordered:
            inbound_id = str(profile.get("inbound_id") or "")
            inbound = INBOUNDS.get(inbound_id) or {}
            inbound_remark = str(inbound.get("remark") or "").strip()
            if not inbound_remark:
                protocol_names = {
                    "vless-ws": "VLESS · WebSocket",
                    "vmess-ws": "VMess · WebSocket",
                    "trojan-ws": "Trojan · WebSocket",
                    "shadowsocks-ws": "Shadowsocks · WebSocket",
                }
                inbound_remark = protocol_names.get(
                    normalize_protocol(profile.get("protocol")),
                    "Inbound",
                )
            lines.append(vless_link_for_link(
                profile,
                profile_id,
                host,
                include_usage=False,
                remark_override=inbound_remark,
            ))
    return lines

def unique_ips_for_uuid(uuid: str) -> set:
    """Return unique IPs currently connected to a specific UUID."""
    return {c.get("ip") for c in connections.values() if c.get("uuid") == uuid and c.get("ip")}

def is_ip_allowed(link: dict | None, uuid: str, ip: str) -> bool:
    """Enforce the concurrent IP limit across all protocol profiles of a User."""
    if link is None:
        return False
    limit = int(link.get("ip_limit", 0) or 0)
    if limit <= 0:
        return True
    profile_ids = logical_user_profile_ids(link, uuid) or {uuid}
    ips = {
        str(connection.get("ip"))
        for connection in connections.values()
        if str(connection.get("uuid") or "") in profile_ids and connection.get("ip")
    }
    if ip in ips:
        return True
    return len(ips) < limit

def client_ip(request: Request) -> str:
    """Return the client IP, honoring Railway/Cloudflare proxy headers."""
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    real_ip = request.headers.get("x-real-ip")
    if real_ip:
        return real_ip.strip()
    return request.client.host if request.client else "Unknown"

# ══════════════════════════════════════════════════════════════════════════════
# Sub-token — custom identifier for subscription URLs
# ══════════════════════════════════════════════════════════════════════════════
import re as _re

_SUB_TOKEN_RE = _re.compile(r"^[A-Za-z0-9_-]{3,32}$")


def find_link_by_key(key: str) -> tuple[str | None, dict | None]:
    """Find a profile by UUID, shared User Sub Token, or logical User ID."""
    if not key:
        return None, None
    if key in LINKS:
        return key, LINKS[key]
    for uid, link in LINKS.items():
        token = (link.get("sub_token") or "").strip()
        if token and token.casefold() == key.casefold():
            return uid, link
    for uid, link in LINKS.items():
        if str(link.get("user_group_id") or "") == key:
            return uid, link
    return None, None


def normalize_sub_token(tok: str, ignore_uid: str | None = None) -> tuple[bool, str]:
    """Validate and normalize a sub_token.
    Returns: (ok, cleaned value or error message)."""
    tok = (tok or "").strip()
    if not tok:
        return True, ""  # Empty means keep it unset (optional)
    if not _SUB_TOKEN_RE.match(tok):
        return False, "Sub Token must be 3–32 characters and may contain letters, numbers, - and _"
    # Profiles belonging to the same logical User may share one Sub Token.
    ignored_group = str((LINKS.get(ignore_uid) or {}).get("user_group_id") or "") if ignore_uid else ""
    for uid, link in LINKS.items():
        if uid == ignore_uid:
            continue
        other_group = str(link.get("user_group_id") or "")
        if ignored_group and other_group == ignored_group:
            continue
        if (link.get("sub_token") or "").strip().casefold() == tok.casefold():
            return False, f"Sub Token \"{tok}\" is already in use"
    return True, tok

# ── Default link ──────────────────────────────────────────────────────────────
_default_link_created = False

async def ensure_default_link():
    global _default_link_created
    if _default_link_created:
        return

    created = False
    async with LINKS_LOCK:
        if not any(l.get("is_default") for l in LINKS.values()):
            uid = hashlib.sha256(f"default{CONFIG['secret']}".encode()).hexdigest()
            uid = f"{uid[:8]}-{uid[8:12]}-{uid[12:16]}-{uid[16:20]}-{uid[20:32]}"
            if uid not in LINKS:
                LINKS[uid] = {
                    "label": "VIP-config",
                    "limit_bytes": 0,
                    "used_bytes": 0,
                    "up_bytes": 0,
                    "down_bytes": 0,
                    "created_at": datetime.now().isoformat(),
                    "active": True,
                    "expires_at": None,
                    "note": "",
                    "is_default": True,
                    "sub_id": None,
                    "protocol": DEFAULT_PROTOCOL,
                    "fingerprint": DEFAULT_FINGERPRINT,
                    "alpn": "",
                    "port": DEFAULT_PORT,
                    "ip_limit": 0,
                    "speed_limit_bytes": DEFAULT_SPEED_LIMIT,
                    "sub_token": "OMIDIRAN",  # Default custom subscription token
                }
                async with INBOUNDS_LOCK:
                    LINKS[uid]["inbound_id"] = ensure_legacy_inbound(
                        INBOUNDS, DEFAULT_PROTOCOL, DEFAULT_PORT
                    )
                created = True
        _default_link_created = True

    if created:
        await save_state()


DEFAULT_USER_LABEL = "𝛰𝑀𝐼𝐷 𝐼𝑅𝐴𝑁 𝑉𝐼𝑃"
DEFAULT_USER_CLIENT_ID = "Telegram-ID-IRAN5090"


async def ensure_default_user_profiles() -> bool:
    """Keep the built-in VIP account in all four WebSocket Inbounds.

    The default account is a single logical user: every protocol profile shares
    the same Xray Client ID, quota and user-group identity, while each profile
    keeps its own internal UUID for its WebSocket route.
    """
    async with LINKS_LOCK:
        default_uid = next(
            (uid for uid, link in LINKS.items() if link.get("is_default")),
            None,
        )
        if not default_uid:
            return False

        base = LINKS[default_uid]
        group_id = str(base.get("user_group_id") or default_uid)
        if base.get("user_group_id") != group_id:
            base["user_group_id"] = group_id

        # Do not silently introduce a duplicate Xray Client ID in another user.
        if _client_uuid_conflicts(
            DEFAULT_USER_CLIENT_ID, set(BUILTIN_INBOUND_IDS),
            ignore_user_group=group_id,
        ):
            current_id = base.get("client_uuid") or _profile_client_credential(default_uid, base)
            try:
                client_uuid = normalize_client_uuid(current_id)
            except ValueError:
                client_uuid = generate_uuid()
            while _client_uuid_conflicts(
                client_uuid, set(BUILTIN_INBOUND_IDS),
                ignore_user_group=group_id,
            ):
                client_uuid = generate_uuid()
            logger.warning(
                "Default VIP Client ID %s is already assigned to another user; "
                "keeping a unique existing/generated ID instead.",
                DEFAULT_USER_CLIENT_ID,
            )
        else:
            client_uuid = DEFAULT_USER_CLIENT_ID

        changed = False
        group_profiles = {
            uid: link for uid, link in LINKS.items()
            if str(link.get("user_group_id") or uid) == group_id
        }
        for profile_id, profile in group_profiles.items():
            desired = {
                "label": DEFAULT_USER_LABEL,
                "user_group_id": group_id,
                "client_uuid": client_uuid,
                "is_default": profile_id == default_uid,
            }
            family, _transport = split_protocol(profile.get("protocol"))
            if family == "trojan":
                desired["password"] = client_uuid
            elif family == "shadowsocks":
                desired["ss_password"] = client_uuid
                desired["ss_method"] = profile.get("ss_method") or "aes-256-gcm"
            for field, value in desired.items():
                if profile.get(field) != value:
                    profile[field] = value
                    changed = True

        template = dict(LINKS[default_uid])
        assigned_inbounds = {
            str(profile.get("inbound_id") or "")
            for profile in group_profiles.values()
            if profile.get("inbound_id")
        }

    if changed:
        await save_state()

    # Snapshot inbound definitions without holding a lock while make_link()
    # performs its own inbound/link locking and persistence operations.
    async with INBOUNDS_LOCK:
        missing_inbounds = [
            dict(INBOUNDS[inbound_id])
            for inbound_id in BUILTIN_INBOUND_IDS
            if inbound_id not in assigned_inbounds and inbound_id in INBOUNDS
        ]

    created_any = False
    for inbound in missing_inbounds:
        try:
            await make_link(
                label=DEFAULT_USER_LABEL,
                limit_bytes=max(0, int(template.get("limit_bytes", 0) or 0)),
                expires_at=template.get("expires_at"),
                note=template.get("note") or "",
                sub_id=template.get("sub_id"),
                protocol=inbound.get("protocol") or DEFAULT_PROTOCOL,
                fingerprint=inbound.get("fingerprint") or DEFAULT_FINGERPRINT,
                alpn=inbound.get("alpn") or "",
                port=int(inbound.get("port") or DEFAULT_PORT),
                ip_limit=max(0, int(template.get("ip_limit", 0) or 0)),
                speed_limit_bytes=max(0, int(template.get("speed_limit_bytes", 0) or 0)),
                sub_token=template.get("sub_token") or "",
                inbound_id=inbound["id"],
                user_group_id=group_id,
                custom_uid=template.get("custom_uid") or "",
                client_uuid=client_uuid,
            )
            created_any = True
        except Exception:
            logger.exception(
                "Could not provision default VIP profile for Inbound %s",
                inbound.get("id", "?"),
            )

    return changed or created_any


def _native_twp_request_host_matches(request: Request, host: str) -> bool:
    supplied = str(request.headers.get("host") or "").strip().lower()
    return supplied in {host.lower(), host.lower() + ":443"}


async def _native_twp_bridge_response(request: Request) -> HTMLResponse | None:
    if not webproxy_native_enabled():
        return None
    pairs = list(request.query_params.multi_items())
    if len(pairs) != 1 or pairs[0][0] != "bridge":
        return None
    candidate = str(pairs[0][1] or "")
    host = webproxy_public_hostname()
    if not host or not _native_twp_request_host_matches(request, host):
        return None
    if not webproxy_runtime_configured() or not (INBOUNDS.get(WEBPROXY_INBOUND_ID) or {}).get("enabled", True):
        return None
    if not await webproxy_runtime_ready():
        return None
    try:
        signing_key = _webproxy_signing_key()
    except Exception:
        logger.exception("Native Web Proxy signing key is not available.")
        return None

    async with WEBPROXY_ASSIGNMENTS_LOCK:
        assignments = {key: dict(value) for key, value in WEBPROXY_ASSIGNMENTS.items()}
    matches = []
    for user_id, assignment in assignments.items():
        if not _native_webproxy_user_allowed(user_id):
            continue
        try:
            secret = native_twp.decode_proxy_secret(str(assignment.get("secret") or ""))
        except ValueError:
            continue
        if native_twp.capability_matches(candidate, secret, host):
            matches.append(str(user_id))
    if len(matches) != 1:
        return None

    bootstrap = native_twp.create_bootstrap_token(signing_key, matches[0], host)
    html, csp = native_twp.render_bridge_page(host, bootstrap)
    return HTMLResponse(content=html, headers={
        "Cache-Control": "no-store",
        "Content-Security-Policy": csp,
        "Referrer-Policy": "no-referrer",
        "X-Content-Type-Options": "nosniff",
        "X-DNS-Prefetch-Control": "off",
        "Permissions-Policy": (
            "accelerometer=(), autoplay=(), camera=(), clipboard-read=(), clipboard-write=(), "
            "display-capture=(), encrypted-media=(), fullscreen=(), geolocation=(), gyroscope=(), "
            "hid=(), idle-detection=(), magnetometer=(), microphone=(), midi=(), payment=(), "
            "picture-in-picture=(), publickey-credentials-create=(), publickey-credentials-get=(), "
            "screen-wake-lock=(), serial=(), usb=(), web-share=(), xr-spatial-tracking=()"
        ),
    })


@app.post("/api/v1/session")
async def native_twp_create_session(request: Request):
    if not webproxy_native_enabled():
        raise HTTPException(status_code=404, detail="Not found")
    host = webproxy_public_hostname()
    if not host or not _native_twp_request_host_matches(request, host):
        raise HTTPException(status_code=404, detail="Not found")
    if not webproxy_runtime_configured() or not (INBOUNDS.get(WEBPROXY_INBOUND_ID) or {}).get("enabled", True):
        raise HTTPException(status_code=404, detail="Web Proxy unavailable")
    if not await webproxy_runtime_ready():
        raise HTTPException(status_code=503, detail="MTProxy backend is not ready")
    if not re.match(r"^application/octet-stream(?:\s*;.*)?$", request.headers.get("content-type", ""), re.I):
        raise HTTPException(status_code=415, detail="Unsupported content type")
    authorization = str(request.headers.get("authorization") or "")
    bootstrap = authorization[7:].strip() if authorization.lower().startswith("bearer ") else ""
    try:
        signing_key = _webproxy_signing_key()
        verified = native_twp.verify_bootstrap_token(signing_key, bootstrap, host)
    except Exception:
        verified = None
    if not verified:
        raise HTTPException(status_code=404, detail="Invalid bootstrap token")

    body = await request.body()
    if len(body) > 65536 or not native_twp.is_hello_frame(body):
        raise HTTPException(status_code=400, detail="Invalid Web Proxy HELLO frame")
    user_id, nonce = verified
    if not _native_webproxy_user_allowed(user_id):
        raise HTTPException(status_code=404, detail="Not authorized")
    registry = _native_twp_registry()
    if not await registry.consume_bootstrap(nonce, time.time() + 120):
        raise HTTPException(status_code=409, detail="Bootstrap token already used")
    async with WEBPROXY_ASSIGNMENTS_LOCK:
        assignment = dict(WEBPROXY_ASSIGNMENTS.get(user_id) or {})
    try:
        user_secret = native_twp.decode_proxy_secret(str(assignment.get("secret") or ""))
        backend_secret = _webproxy_backend_secret_bytes()
        backend_port = int(os.environ.get("WEBPROXY_BACKEND_PORT", "2398") or 2398)
        if not 1 <= backend_port <= 65535:
            raise ValueError("Invalid MTProxy backend port")
        session = await registry.create(
            host=host,
            user_id=user_id,
            user_secret=user_secret,
            backend_secret=backend_secret,
            backend_host="127.0.0.1",
            backend_port=backend_port,
            on_bytes=_native_twp_account,
            is_authorized=_native_webproxy_user_allowed,
            on_throttle=_native_twp_throttle,
        )
    except Exception as exc:
        logger.exception("Could not create native Web Proxy session.")
        raise HTTPException(status_code=503, detail="Web Proxy relay is not ready") from exc
    if session is None:
        raise HTTPException(
            status_code=503,
            detail="Telegram Web Proxy is at its concurrent session capacity. Retry shortly.",
            headers={"Retry-After": "5"},
        )

    log_activity("connection", f"Native Web Proxy session created for user {user_id[:8]}", "info")
    return Response(
        content=native_twp.WELCOME_FRAME,
        status_code=200,
        media_type="application/octet-stream",
        headers={
            "Cache-Control": "no-store",
            "X-Session-Token": session.token,
            "X-Carrier-Mode": "websocket",
            "X-Down-Cursor": "0",
        },
    )


@app.delete("/api/v1/session")
async def native_twp_delete_session(request: Request):
    if not webproxy_native_enabled():
        return Response(status_code=204, headers={"Cache-Control": "no-store"})
    host = webproxy_public_hostname()
    authorization = str(request.headers.get("authorization") or "")
    token = authorization[7:].strip() if authorization.lower().startswith("bearer ") else ""
    try:
        valid = bool(host and native_twp.verify_session_token(_webproxy_signing_key(), host, token))
    except Exception:
        valid = False
    if valid:
        await _native_twp_registry().drop(token, "client_session_delete")
    return Response(status_code=204, headers={"Cache-Control": "no-store"})


@app.websocket("/api/v1/ws")
async def native_twp_websocket(ws: WebSocket):
    if not webproxy_native_enabled():
        await ws.close(code=1008, reason="unavailable")
        return
    host = webproxy_public_hostname()
    if not host or not _native_twp_request_host_matches(ws, host):
        await ws.close(code=1008, reason="invalid host")
        return
    protocols = [
        item.strip() for item in (ws.headers.get("sec-websocket-protocol") or "").split(",")
        if item.strip()
    ]
    expected_protocol = next((p for p in protocols if p.startswith("tproxy-v1.")), "")
    token = expected_protocol[len("tproxy-v1."):] if expected_protocol else ""
    try:
        signing_key = _webproxy_signing_key()
        valid_token = native_twp.verify_session_token(signing_key, host, token)
    except Exception:
        valid_token = False
    if not valid_token:
        await ws.close(code=1008, reason="unauthorized")
        return
    registry = _native_twp_registry()
    session = await registry.get(token)
    if session is None or session.closed or not _native_webproxy_user_allowed(session.user_id):
        await registry.drop(token, "unauthorized_websocket")
        await ws.close(code=1008, reason="not authorized")
        return

    async def send_frame(data: bytes):
        await ws.send_bytes(data)

    if not await session.attach(send_frame):
        await ws.close(code=1008, reason="session already attached")
        return

    forwarded_ip = str(ws.headers.get("x-forwarded-for") or "").split(",", 1)[0].strip()
    if not forwarded_ip and ws.client:
        forwarded_ip = str(ws.client.host)
    connection_id = secrets.token_urlsafe(9)
    connection_ip = forwarded_ip or "Unknown"
    ip_limit_exceeded = False
    async with NATIVE_TWP_IP_LOCK:
        user_profiles = [
            (key, link) for key, link in LINKS.items()
            if str(link.get("user_group_id") or key) == session.user_id
        ]
        profile_id = user_profiles[0][0] if user_profiles else ""
        try:
            ip_limit = max(0, int(user_profiles[0][1].get("ip_limit", 0) or 0)) if user_profiles else 0
        except (TypeError, ValueError):
            ip_limit = 0
        profile_ids = {key for key, _link in user_profiles}
        active_ips = {
            str(item.get("ip") or "")
            for item in connections.values()
            if (
                str(item.get("user_id") or "") == session.user_id
                or str(item.get("uuid") or "") in profile_ids
            ) and item.get("ip")
        }
        ip_limit_exceeded = (
            ip_limit > 0 and connection_ip not in active_ips and len(active_ips) >= ip_limit
        )
        if not ip_limit_exceeded:
            connections[connection_id] = {
                "uuid": profile_id,
                "user_id": session.user_id,
                "ip": connection_ip,
                "transport": "telegram-webproxy",
                "protocol": "telegram-webproxy",
                "inbound_id": WEBPROXY_INBOUND_ID,
                "connected_at": datetime.now().isoformat(),
                "bytes": 0,
            }
            NATIVE_TWP_CONNECTIONS[token] = connection_id
    if ip_limit_exceeded:
        await registry.drop(token, "user_ip_limit")
        await ws.close(code=1008, reason="IP limit reached")
        return
    try:
        await ws.accept(subprotocol=expected_protocol)
        while True:
            receive_task = asyncio.create_task(ws.receive())
            close_task = asyncio.create_task(session.closed_event.wait())
            done, pending = await asyncio.wait(
                {receive_task, close_task},
                return_when=asyncio.FIRST_COMPLETED,
            )
            if close_task in done and session.closed:
                if not receive_task.done():
                    receive_task.cancel()
                    await asyncio.gather(receive_task, return_exceptions=True)
                try:
                    await ws.close(code=1008, reason="session revoked or expired")
                except Exception:
                    pass
                break
            close_task.cancel()
            await asyncio.gather(close_task, return_exceptions=True)
            message = receive_task.result()
            if message.get("type") == "websocket.disconnect":
                break
            payload = message.get("bytes")
            if payload is None:
                await session.shutdown("text_message_not_allowed")
                await ws.close(code=1003, reason="binary frames required")
                break
            if not payload:
                continue
            if not _native_webproxy_user_allowed(session.user_id):
                await registry.drop(token, "user_no_longer_authorized")
                await ws.close(code=1008, reason="not authorized")
                break
            await session.on_ws_message(bytes(payload))
            if session.closed:
                break
    except WebSocketDisconnect:
        pass
    except Exception:
        logger.exception("Native Web Proxy WebSocket failed.")
        stats["total_errors"] += 1
    finally:
        NATIVE_TWP_CONNECTIONS.pop(token, None)
        connections.pop(connection_id, None)
        await registry.drop(token, "websocket_closed")


# ── Basic endpoints ───────────────────────────────────────────────────────────
@app.get("/", response_class=HTMLResponse)
async def root(request: Request):
    native_bridge = await _native_twp_bridge_response(request)
    if native_bridge is not None:
        return native_bridge
    token = request.cookies.get(SESSION_COOKIE)
    if await is_valid_session(token):
        return RedirectResponse(url="/dashboard")
    return HTMLResponse(content=LOGIN_HTML)

@app.get("/health")
async def health():
    manager = XRAY_MANAGER
    if manager is not None and not manager.running:
        raise HTTPException(status_code=503, detail="Xray Core is unavailable")
    return {
        "status": "ok",
        "xray": "running" if manager is not None else "disabled",
        "connections": len(connections),
        "uptime": uptime(),
    }

# ── Subscription (single link) ────────────────────────────────────────────────
@app.get("/sub/{uuid}")
async def subscription_single(uuid: str, request: Request):
    import base64
    async with LINKS_LOCK:
        real_uid, origin = find_link_by_key(uuid)
        if not origin:
            raise HTTPException(status_code=404, detail="not found or inactive")
        group_id = str(origin.get("user_group_id") or real_uid)
        profiles = [
            (profile_id, dict(profile))
            for profile_id, profile in LINKS.items()
            if str(profile.get("user_group_id") or profile_id) == group_id
        ]
    active_profiles = [
        (profile_id, profile) for profile_id, profile in profiles
        if is_link_allowed(profile)
    ]
    if not active_profiles:
        raise HTTPException(status_code=404, detail="not found or inactive")

    host = get_host(request)
    lines = subscription_link_lines(active_profiles, host)
    label = str(origin.get("label") or "User")

    # Browser → render the original dedicated OMID subscription details page.
    # VPN clients continue below to receive the Base64 subscription payload.
    if is_browser_request(request):
        from public_page import get_single_config_page_html
        return HTMLResponse(content=get_single_config_page_html(uuid))

    content = base64.b64encode("\n".join(lines).encode()).decode()
    return Response(
        content=content,
        media_type="text/plain",
        headers={
            "profile-title": quote(label),
            "support-url": SUPPORT_URL,
            "profile-update-interval": "12",
        },
    )
@app.get("/sub-all")
async def subscription_all(request: Request):
    import base64
    is_auth = await is_valid_session(request.cookies.get(SESSION_COOKIE))
    browser = is_browser_request(request)

    # Browser request
    if browser:
        if not is_auth:
            return RedirectResponse(url="/")
        # Authenticated admin → Admin UI
        from public_page import get_admin_all_page_html
        return HTMLResponse(content=get_admin_all_page_html())

    # Client request → base64
    if not is_auth:
        raise HTTPException(status_code=401, detail="unauthorized")
    host = get_host(request)
    async with LINKS_LOCK:
        subscription_profiles = [
            (uid, dict(profile))
            for uid, profile in LINKS.items()
            if is_link_allowed(profile)
        ]
    lines = subscription_link_lines(subscription_profiles, host)
    content = base64.b64encode("\n".join(lines).encode()).decode()
    return Response(content=content, media_type="text/plain")

# ══════════════════════════════════════════════════════════════════════════════
# SUB GROUP endpoints
# ══════════════════════════════════════════════════════════════════════════════

@app.post("/api/subs")
async def create_sub(request: Request, _=Depends(require_auth)):
    body = await request.json()
    name = (body.get("name") or "New Group").strip()[:60]
    desc = (body.get("desc") or "").strip()[:200]
    password = (body.get("password") or "").strip()
    sub_id = generate_uuid()
    uuid_key = secrets.token_urlsafe(16)
    async with SUBS_LOCK:
        SUBS[sub_id] = {
            "name": name,
            "desc": desc,
            "password_hash": hash_password(password) if password else None,
            "uuid_key": uuid_key,
            "created_at": datetime.now().isoformat(),
            "link_ids": [],
        }
    await save_state()
    log_activity("sub", f'Group "{name}" created', "ok")
    host = get_host(request)
    return {
        "sub_id": sub_id,
        **SUBS[sub_id],
        "public_url": f"https://{host}/p/{uuid_key}",
        "sub_url": f"https://{host}/sub-group/{uuid_key}",
    }

@app.get("/api/subs")
async def list_subs(request: Request, _=Depends(require_auth)):
    host = get_host(request)
    async with SUBS_LOCK:
        snap_subs = dict(SUBS)
    async with LINKS_LOCK:
        snap_links = dict(LINKS)
    result = []
    for sid, s in snap_subs.items():
        link_ids = s.get("link_ids", [])
        active_count = sum(1 for lid in link_ids if is_link_allowed(snap_links.get(lid)))
        total_used = sum(snap_links[lid].get("used_bytes", 0) for lid in link_ids if lid in snap_links)
        result.append({
            "sub_id": sid,
            **s,
            "password_hash": None,
            "has_password": s.get("password_hash") is not None,
            "links_count": len(link_ids),
            "active_count": active_count,
            "total_used_bytes": total_used,
            "total_used_fmt": fmt_bytes(total_used),
            "public_url": f"https://{host}/p/{s['uuid_key']}",
            "sub_url": f"https://{host}/sub-group/{s['uuid_key']}",
        })
    result.sort(key=lambda x: x["created_at"], reverse=True)
    return {"subs": result}

@app.patch("/api/subs/{sub_id}")
async def update_sub(sub_id: str, request: Request, _=Depends(require_auth)):
    body = await request.json()
    async with SUBS_LOCK:
        if sub_id not in SUBS:
            raise HTTPException(status_code=404, detail="sub not found")
        s = SUBS[sub_id]
        if "name" in body:
            s["name"] = str(body["name"])[:60]
        if "desc" in body:
            s["desc"] = str(body["desc"])[:200]
        if "password" in body:
            pw = str(body["password"]).strip()
            s["password_hash"] = hash_password(pw) if pw else None
        if "link_ids" in body:
            s["link_ids"] = list(body["link_ids"])
    await save_state()
    return {"ok": True}

@app.delete("/api/subs/{sub_id}")
async def delete_sub(sub_id: str, _=Depends(require_auth)):
    async with SUBS_LOCK:
        if sub_id not in SUBS:
            raise HTTPException(status_code=404, detail="sub not found")
        name = SUBS[sub_id].get("name", sub_id)
        del SUBS[sub_id]
    async with LINKS_LOCK:
        for link in LINKS.values():
            if link.get("sub_id") == sub_id:
                link["sub_id"] = None
    await save_state()
    log_activity("sub", f'Group "{name}" deleted', "warn")
    return {"ok": True, "deleted": sub_id}

@app.post("/api/subs/{sub_id}/links")
async def assign_link_to_sub(sub_id: str, request: Request, _=Depends(require_auth)):
    body = await request.json()
    link_id = str(body.get("link_id", ""))
    action = str(body.get("action", "add"))
    async with SUBS_LOCK:
        if sub_id not in SUBS:
            raise HTTPException(status_code=404, detail="sub not found")
        s = SUBS[sub_id]
        ids = s.setdefault("link_ids", [])
        if action == "add":
            if link_id not in ids:
                ids.append(link_id)
        else:
            if link_id in ids:
                ids.remove(link_id)
    async with LINKS_LOCK:
        if link_id in LINKS:
            LINKS[link_id]["sub_id"] = sub_id if action == "add" else None
    await save_state()
    return {"ok": True}

# ── Public sub-group subscription file ───────────────────────────────────────
@app.get("/sub-group/{uuid_key}")
async def sub_group_subscription(uuid_key: str, request: Request):
    import base64
    async with SUBS_LOCK:
        sub = next((s for s in SUBS.values() if s.get("uuid_key") == uuid_key), None)
    if not sub:
        raise HTTPException(status_code=404, detail="not found")

    # Browser → subscription-group UI
    if is_browser_request(request):
        try:
            from public_page import get_public_page_html
            return HTMLResponse(content=get_public_page_html(uuid_key))
        except ImportError:
            pass  # Fall back to base64 if the UI module is unavailable

    if sub.get("password_hash"):
        pw = request.query_params.get("pw", "")
        if hash_password(pw) != sub["password_hash"]:
            raise HTTPException(status_code=403, detail="wrong password")

    host = get_host(request)
    link_ids = sub.get("link_ids", [])
    async with LINKS_LOCK:
        subscription_profiles = [
            (lid, dict(LINKS[lid]))
            for lid in link_ids
            if lid in LINKS and is_link_allowed(LINKS[lid])
        ]
    lines = subscription_link_lines(subscription_profiles, host)

    content = base64.b64encode("\n".join(lines).encode()).decode()
    return Response(
        content=content,
        media_type="text/plain",
        headers={
            "profile-title": quote(sub["name"]),
            "support-url": SUPPORT_URL,
            "profile-update-interval": "12",
        }
    )

# ── Auth endpoints ────────────────────────────────────────────────────────────
@app.post("/api/login")
async def api_login(request: Request):
    body = await request.json()
    ip = client_ip(request)
    username = str(body.get("username", "")).strip()
    password = str(body.get("password", ""))
    async with AUTH_LOCK:
        stored_username = str(AUTH["username"])
        stored_hash = str(AUTH["password_hash"])
        if (
            not hmac.compare_digest(username, stored_username)
            or not hmac.compare_digest(hash_password(password), stored_hash)
        ):
            token = None
        else:
            token = await create_session()
    if token is None:
        log_activity("auth", f"Failed login attempt from {ip}", "err")
        raise HTTPException(status_code=401, detail="Invalid username or password")
    log_activity("auth", f"Successful panel login from {ip}", "ok")
    resp = JSONResponse({"ok": True})
    resp.set_cookie(SESSION_COOKIE, token, max_age=SESSION_TTL, httponly=True, samesite="lax", path="/")
    return resp

@app.post("/api/logout")
async def api_logout(request: Request):
    await destroy_session(request.cookies.get(SESSION_COOKIE))
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(SESSION_COOKIE, path="/")
    return resp

@app.get("/api/me")
async def api_me(request: Request):
    return {"authenticated": await is_valid_session(request.cookies.get(SESSION_COOKIE))}

@app.get("/api/account")
async def api_account(_=Depends(require_auth)):
    return {"username": AUTH["username"]}

@app.post("/api/change-credentials")
async def api_change_credentials(request: Request, token=Depends(require_auth)):
    body = await request.json()
    current_username = str(body.get("current_username", "")).strip()
    current_password = str(body.get("current_password", ""))
    new_username = str(body.get("new_username", "")).strip()
    new_password = str(body.get("new_password", ""))

    if not current_username:
        raise HTTPException(status_code=400, detail="Enter your current username")
    if not current_password:
        raise HTTPException(status_code=400, detail="Enter your current password")
    if not new_username:
        raise HTTPException(status_code=400, detail="Enter a new username")
    if len(new_username) < 3 or len(new_username) > 32:
        raise HTTPException(status_code=400, detail="New username must be 3–32 characters long")
    if any(ch.isspace() for ch in new_username):
        raise HTTPException(status_code=400, detail="Username must not contain spaces")
    if len(new_password) < 8:
        raise HTTPException(status_code=400, detail="New password must be at least 8 characters")
    if not re.search(r"[A-Za-z]", new_password) or not re.search(r"[0-9]", new_password):
        raise HTTPException(status_code=400, detail="New password must contain at least one letter and one number")

    async with AUTH_LOCK:
        if not hmac.compare_digest(current_username, str(AUTH["username"])):
            raise HTTPException(status_code=400, detail="Current username is incorrect")
        supplied_hash = hash_password(current_password)
        if not hmac.compare_digest(supplied_hash, str(AUTH["password_hash"])):
            raise HTTPException(status_code=400, detail="Current password is incorrect")

        changed = []
        if new_username != AUTH["username"]:
            AUTH["username"] = new_username
            changed.append("username")
        new_hash = hash_password(new_password)
        if not hmac.compare_digest(new_hash, str(AUTH["password_hash"])):
            AUTH["password_hash"] = new_hash
            changed.append("password")

        if not changed:
            raise HTTPException(status_code=400, detail="The new credentials are identical to the current credentials")

        # Every old stateless session is invalidated by the auth fingerprint.
        # The current browser receives one fresh cookie in the response.
        fresh_token = await create_session()
        await save_state()

    log_activity("auth", f'Panel credentials changed: {", ".join(changed)}', "ok")
    resp = JSONResponse({"ok": True, "username": AUTH["username"]})
    resp.set_cookie(SESSION_COOKIE, fresh_token, max_age=SESSION_TTL, httponly=True, samesite="lax", path="/")
    return resp

# The old password-only endpoint is retired. Keeping it as an explicit
# Gone response prevents older dashboard code from bypassing current-username
# verification and the new credential policy.
@app.post("/api/change-password")
async def api_change_password_legacy(_request: Request, _token=Depends(require_auth)):
    raise HTTPException(
        status_code=410,
        detail="This endpoint is retired. Use /api/change-credentials with your current and new username and password.",
    )

# ── Stats ─────────────────────────────────────────────────────────────────────
@app.get("/stats")
async def get_stats(_=Depends(require_auth)):
    async with LINKS_LOCK:
        snap = dict(LINKS)
    return {
        "active_connections": len(connections),
        "total_traffic_mb": round(stats["total_bytes"] / (1024 ** 2), 2),
        "total_requests": stats["total_requests"],
        "total_errors": stats["total_errors"],
        "uptime": uptime(),
        "timestamp": datetime.now().isoformat(),
        "hourly": dict(hourly_traffic),
        "recent_errors": list(error_logs)[-10:],
        "unique_errors": len(error_logs),
        "links_count": len(snap),
        "active_links": sum(1 for l in snap.values() if is_link_allowed(l)),
        "expired_links": sum(1 for l in snap.values() if is_link_expired(l)),
        "subs_count": len(SUBS),
    }

# ── Activity Logs ─────────────────────────────────────────────────────────────
# ── System resources (dashboard "Server Resources" card) ─────────────────────
# psutil-free: reads /proc (+ cgroup limits inside containers). On platforms
# without /proc every field degrades to null and the card shows "—".
_SYS_STATE: dict = {}

def _sys_cpu_times():
    with open("/proc/stat") as f:
        vals = [int(x) for x in f.readline().split()[1:]]
    idle = vals[3] + (vals[4] if len(vals) > 4 else 0)   # idle + iowait
    return idle, sum(vals[:8])                           # guest is already inside user/nice

def _sys_net_bytes():
    rx = tx = 0
    with open("/proc/net/dev") as f:
        for line in list(f)[2:]:
            name, data = line.split(":", 1)
            if name.strip() == "lo":
                continue
            cols = data.split()
            rx += int(cols[0])
            tx += int(cols[8])
    return rx, tx

def _sys_memory():
    info = {}
    with open("/proc/meminfo") as f:
        for line in f:
            k, v = line.split(":", 1)
            info[k] = int(v.split()[0]) * 1024
    total = info["MemTotal"]
    used = total - info.get("MemAvailable", info.get("MemFree", 0))
    # Inside a container prefer the cgroup limit (cgroup v2, then v1)
    for lim, cur, stat, key in (
        ("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory.current", "/sys/fs/cgroup/memory.stat", "inactive_file"),
        ("/sys/fs/cgroup/memory/memory.limit_in_bytes", "/sys/fs/cgroup/memory/memory.usage_in_bytes", "/sys/fs/cgroup/memory/memory.stat", "total_inactive_file"),
    ):
        try:
            lim_s = open(lim).read().strip()
            if lim_s == "max" or int(lim_s) >= total:
                continue
            c_total = int(lim_s)
            c_used = int(open(cur).read().strip())
            try:
                for line in open(stat):
                    if line.startswith(key + " "):
                        c_used -= int(line.split()[1])
                        break
            except Exception:
                pass
            return c_total, max(0, c_used)
        except Exception:
            continue
    return total, used

@app.get("/api/system")
async def get_system(_=Depends(require_auth)):
    import shutil
    now = time.monotonic()
    out = {
        "platform": _sys.platform, "cores": os.cpu_count(), "load": None,
        "cpu_percent": None, "mem_total": None, "mem_used": None, "mem_percent": None,
        "disk_total": None, "disk_used": None, "disk_percent": None,
        "net_rx_bps": None, "net_tx_bps": None, "net_rx_total": None, "net_tx_total": None,
    }
    try:
        out["load"] = [round(x, 2) for x in os.getloadavg()]
    except Exception:
        pass
    # CPU % and network rate are deltas between two samples (>= 1s apart)
    try:
        cpu, net = _sys_cpu_times(), _sys_net_bytes()
        st = _SYS_STATE
        if "t" not in st:
            await asyncio.sleep(0.25)
            st.update(t=now, cpu=cpu, net=net, rates=None)
            cpu, net, now = _sys_cpu_times(), _sys_net_bytes(), time.monotonic()
        if now - st["t"] >= 1.0 or st.get("rates") is None:
            dt = max(now - st["t"], 0.001)
            d_idle, d_total = cpu[0] - st["cpu"][0], cpu[1] - st["cpu"][1]
            pct = round(max(0.0, min(100.0, 100.0 * (1 - d_idle / d_total))), 1) if d_total > 0 else None
            st["rates"] = (pct, max(0, (net[0] - st["net"][0]) / dt), max(0, (net[1] - st["net"][1]) / dt))
            st.update(t=now, cpu=cpu, net=net)
        out["cpu_percent"], out["net_rx_bps"], out["net_tx_bps"] = st["rates"]
        out["net_rx_total"], out["net_tx_total"] = net
    except Exception:
        pass
    try:
        total, used = _sys_memory()
        out.update(mem_total=total, mem_used=used, mem_percent=round(100.0 * used / total, 1) if total else None)
    except Exception:
        pass
    try:
        du = shutil.disk_usage("/")
        out.update(disk_total=du.total, disk_used=du.used, disk_percent=round(100.0 * du.used / du.total, 1))
    except Exception:
        pass
    return out

@app.get("/api/activity")
async def get_activity(_=Depends(require_auth)):
    return {"logs": list(activity_logs)[-500:]}

@app.post("/api/activity/clear")
async def clear_activity(_=Depends(require_auth)):
    activity_logs.clear()
    _activity_index.clear()
    return {"ok": True}

@app.get("/api/errors")
async def get_errors(_=Depends(require_auth)):
    return {"errors": list(error_logs), "total_errors": stats["total_errors"]}

@app.post("/api/errors/clear")
async def clear_errors(_=Depends(require_auth)):
    error_logs.clear()
    stats["total_errors"] = 0
    return {"ok": True}

# ── Live connections (with IP) ────────────────────────────────────────────────
@app.get("/api/connections")
async def get_connections(_=Depends(require_auth)):
    """
    Return per-session live data plus a backwards-compatible IP aggregation.

    Session bytes are transient counters for the currently open tunnel. Account
    usage is calculated separately from the persisted logical User quota counters,
    so a reconnect cannot make the displayed account consumption move backwards.
    """
    async with LINKS_LOCK:
        # Capture usage counters and session entries together. Relay quota updates
        # also acquire LINKS_LOCK, so the account-usage part of this response is a
        # detached snapshot that cannot be changed halfway through aggregation.
        link_snapshot = {key: dict(value) for key, value in LINKS.items()}
        connection_snapshot = [
            (str(conn_id), dict(value))
            for conn_id, value in list(connections.items())
            if isinstance(value, dict)
        ]
    async with INBOUNDS_LOCK:
        inbound_snapshot = {key: dict(value) for key, value in INBOUNDS.items()}

    def safe_nonnegative_int(value) -> int:
        try:
            return max(0, int(value or 0))
        except (TypeError, ValueError, OverflowError):
            return 0

    user_usage: dict[str, dict] = {}
    for profile_id, link in link_snapshot.items():
        user_id = str(link.get("user_group_id") or profile_id)
        item = user_usage.setdefault(user_id, {
            "used_bytes": 0,
            "limit_bytes": safe_nonnegative_int(link.get("limit_bytes")),
            "label": str(link.get("label") or "Unknown"),
            "ip_limit": safe_nonnegative_int(link.get("ip_limit")),
            "profile_count": 0,
        })
        item["used_bytes"] += safe_nonnegative_int(link.get("used_bytes"))
        item["profile_count"] += 1
        # The logical User policy is shared; use the first available value if
        # older profile data contains a missing or inconsistent copy.
        if not item["limit_bytes"]:
            item["limit_bytes"] = safe_nonnegative_int(link.get("limit_bytes"))

    raw_sessions = []
    grouped_by_ip: dict[str, dict] = {}
    user_sessions: dict[str, int] = {}
    user_ips: dict[str, set[str]] = {}
    total_session_bytes = 0

    for conn_id, connection in connection_snapshot:
        profile_id = str(connection.get("uuid") or "")
        link = link_snapshot.get(profile_id) or {}
        user_id = str(connection.get("user_id") or link.get("user_group_id") or profile_id or "unknown")
        usage = user_usage.get(user_id, {})
        ip = str(connection.get("ip") or "Unknown")
        session_bytes = safe_nonnegative_int(connection.get("bytes"))
        connected_at = str(connection.get("connected_at") or "")
        transport = str(connection.get("transport") or link.get("protocol") or "unknown")
        protocol = str(connection.get("protocol") or link.get("protocol") or transport)
        inbound_id = str(connection.get("inbound_id") or link.get("inbound_id") or "")
        inbound = inbound_snapshot.get(inbound_id) or {}
        account_used = safe_nonnegative_int(usage.get("used_bytes"))
        account_limit = safe_nonnegative_int(usage.get("limit_bytes"))
        account_remaining = max(0, account_limit - account_used) if account_limit > 0 else 0
        usage_percent = (
            min(100.0, round(account_used * 100.0 / account_limit, 1))
            if account_limit > 0 else None
        )
        user_label = str(usage.get("label") or link.get("label") or "Unknown")
        inbound_name = str(inbound.get("remark") or inbound.get("name") or inbound_id or protocol)

        raw_sessions.append({
            "connection_id": conn_id,
            "uuid": profile_id,
            "user_id": user_id,
            "label": user_label,
            "profile_label": inbound_name,
            "inbound_id": inbound_id,
            "ip": ip,
            "protocol": protocol,
            "transport": transport,
            "connected_at": connected_at,
            "bytes": session_bytes,
            "bytes_fmt": fmt_bytes(session_bytes),
            "user_used_bytes": account_used,
            "user_used_fmt": fmt_bytes(account_used),
            "user_limit_bytes": account_limit,
            "user_limit_fmt": fmt_bytes(account_limit) if account_limit > 0 else "Unlimited",
            "user_remaining_bytes": account_remaining,
            "user_remaining_fmt": fmt_bytes(account_remaining) if account_limit > 0 else "Unlimited",
            "user_usage_percent": usage_percent,
            "user_ip_limit": safe_nonnegative_int(usage.get("ip_limit")),
        })
        total_session_bytes += session_bytes
        user_sessions[user_id] = user_sessions.get(user_id, 0) + 1
        user_ips.setdefault(user_id, set()).add(ip)

        group = grouped_by_ip.get(ip)
        if group is None:
            group = {
                "ip": ip,
                "sessions": 0,
                "bytes": 0,
                "labels": set(),
                "transports": set(),
                "first_connected_at": connected_at or None,
                "last_connected_at": connected_at or None,
            }
            grouped_by_ip[ip] = group
        group["sessions"] += 1
        group["bytes"] += session_bytes
        group["labels"].add(user_label)
        group["transports"].add(transport)
        if connected_at:
            if not group["first_connected_at"] or connected_at < group["first_connected_at"]:
                group["first_connected_at"] = connected_at
            if not group["last_connected_at"] or connected_at > group["last_connected_at"]:
                group["last_connected_at"] = connected_at

    for session in raw_sessions:
        session["user_connection_count"] = user_sessions.get(session["user_id"], 1)
        session["user_connected_ips"] = len(user_ips.get(session["user_id"], set()))

    raw_sessions.sort(
        key=lambda item: item.get("connected_at") or "",
        reverse=True,
    )

    legacy_connections = []
    for group in grouped_by_ip.values():
        legacy_connections.append({
            "ip": group["ip"],
            "sessions": group["sessions"],
            "labels": sorted(group["labels"]),
            "label": " · ".join(sorted(group["labels"])) if group["labels"] else "Unknown",
            "transports": sorted(group["transports"]),
            "bytes": group["bytes"],
            "bytes_fmt": fmt_bytes(group["bytes"]),
            "connected_at": group["first_connected_at"],
            "last_connected_at": group["last_connected_at"],
        })
    legacy_connections.sort(key=lambda item: item.get("last_connected_at") or "", reverse=True)

    unique_ips = len(grouped_by_ip)
    active_users = len(user_sessions)
    return {
        # Compatibility field: one aggregate row per IP, as in previous builds.
        "connections": legacy_connections,
        # New UI: one record per authenticated live session.
        "sessions": raw_sessions,
        "count": unique_ips,
        "raw_count": len(raw_sessions),
        "active_users": active_users,
        "total_session_bytes": total_session_bytes,
        "total_session_bytes_fmt": fmt_bytes(total_session_bytes),
        "updated_at": datetime.now().isoformat(),
    }

# ── Shared link create/delete helpers (used by API and Telegram bot) ───────
async def make_link(
    label: str = "New Link",
    limit_bytes: int = 0,
    expires_at: str | None = None,
    note: str = "",
    sub_id: str | None = None,
    protocol: str = DEFAULT_PROTOCOL,
    fingerprint: str = DEFAULT_FINGERPRINT,
    alpn: str = "",
    port: int = DEFAULT_PORT,
    ip_limit: int = 0,
    speed_limit_bytes: int = 0,
    sub_token: str = "",
    inbound_id: str | None = None,
    user_group_id: str | None = None,
    custom_uid: str = "",
    client_uuid: str | None = None,
) -> tuple[str, dict]:
    protocol = normalize_protocol(protocol)
    fingerprint = (fingerprint or DEFAULT_FINGERPRINT).strip().lower()
    if fingerprint not in FINGERPRINTS:
        fingerprint = DEFAULT_FINGERPRINT
    if not (MIN_PORT <= port <= MAX_PORT):
        port = DEFAULT_PORT
    async with INBOUND_ASSIGN_LOCK:
        async with INBOUNDS_LOCK:
            selected_id = str(inbound_id or BUILTIN_INBOUND_BY_PROTOCOL.get(protocol) or "")
            if selected_id not in BUILTIN_INBOUND_IDS:
                raise ValueError("New users can only use the four built-in WebSocket Inbounds.")
            selected_inbound = INBOUNDS.get(selected_id)
            if (
                selected_inbound is None
                or selected_inbound.get("source") != "builtin"
                or not selected_inbound.get("readonly")
            ):
                raise ValueError("The selected built-in Inbound is not initialized.")
            if not selected_inbound.get("enabled", True):
                raise ValueError("The selected Inbound is disabled.")
            selected_protocol = normalize_protocol(selected_inbound.get("protocol"))
            if selected_protocol not in CREATABLE_PROTOCOLS:
                raise ValueError("Only the four built-in WebSocket protocols can be assigned.")
            if inbound_id and selected_protocol != protocol:
                raise ValueError("Selected Inbound protocol does not match the requested profile.")
            protocol = selected_protocol
            port = int(selected_inbound.get("port") or DEFAULT_PORT)
            fingerprint = str(selected_inbound.get("fingerprint") or fingerprint)
            alpn = str(selected_inbound.get("alpn") or alpn)
            inbound_id = selected_id
        uid = generate_uuid()
        client_uuid = normalize_client_uuid(client_uuid) if client_uuid else generate_uuid()
        protocol_family = split_protocol(protocol)[0]
        # One logical User keeps one client credential across its selected Inbounds.
        # Trojan and Shadowsocks are password-based, so they use the same UUID-shaped
        # credential as their password while their relay paths remain profile-specific.
        trojan_password = client_uuid if protocol_family == "trojan" else ""
        ss_password = client_uuid if protocol_family == "shadowsocks" else ""
        async with LINKS_LOCK:
            if _client_uuid_conflicts(
                client_uuid,
                {str(inbound_id or "")},
                ignore_user_group=str(user_group_id or uid),
            ):
                raise ValueError("This Client UUID is already used in the selected Inbound.")
            LINKS[uid] = {
            "label": (label or "New Link").strip()[:60] or "New Link",
            "limit_bytes": max(0, limit_bytes),
            "used_bytes": 0,
                    "up_bytes": 0,
                    "down_bytes": 0,
            "created_at": datetime.now().isoformat(),
            "active": True,
            "expires_at": expires_at,
            "note": (note or "").strip()[:200],
            "is_default": False,
            "sub_id": sub_id,
            "inbound_id": inbound_id,
            "protocol": protocol,
            "password": trojan_password,
            "ss_password": ss_password,
            "ss_method": "aes-256-gcm" if ss_password else "",
            "fingerprint": fingerprint,
            "alpn": (alpn or "").strip()[:100],
            "port": port,
            "ip_limit": max(0, ip_limit),
            "speed_limit_bytes": max(0, speed_limit_bytes),
            "sub_token": (sub_token or "").strip(),
            "user_group_id": str(user_group_id or uid).strip()[:64],
            "client_uuid": client_uuid,
            "custom_uid": re.sub(r"[\x00-\x1f\x7f]", "", str(custom_uid or "")).strip()[:64],
            }
    if sub_id:
        async with SUBS_LOCK:
            if sub_id in SUBS:
                ids = SUBS[sub_id].setdefault("link_ids", [])
                if uid not in ids:
                    ids.append(uid)
    await save_state()
    await _sync_xray_link(uid)
    log_activity("link", f'Config "{LINKS[uid]["label"]}" created', "ok")
    return uid, LINKS[uid]

async def remove_link(uid: str) -> str | None:
    async with LINKS_LOCK:
        if uid not in LINKS:
            return None
        label = LINKS[uid].get("label", uid)
        sub_id = LINKS[uid].get("sub_id")
        user_group_id = str(LINKS[uid].get("user_group_id") or uid)
        del LINKS[uid]
    if sub_id:
        async with SUBS_LOCK:
            if sub_id in SUBS:
                ids = SUBS[sub_id].get("link_ids", [])
                if uid in ids:
                    ids.remove(uid)
    try:
        from speed_limit import reset_bucket
        reset_bucket(uid, group_id=user_group_id)
    except Exception:
        logger.debug("Could not reset speed bucket for removed profile %s", uid[:8], exc_info=True)
    await save_state()
    await _sync_xray_link(uid)
    log_activity("link", f'Config "{label}" deleted', "err")
    return label

async def set_link_active(uid: str, active: bool) -> dict | None:
    async with LINKS_LOCK:
        if uid not in LINKS:
            return None
        LINKS[uid]["active"] = bool(active)
        label = LINKS[uid]["label"]
    log_activity("link", f'Config "{label}" {"enabled" if active else "disabled"}', "ok" if active else "warn")
    await save_state()
    await _sync_xray_link(uid)
    return LINKS[uid]

async def update_link_field(uid: str, field: str, value) -> dict | None:
    """Update a profile field while respecting fixed Inbounds and logical users."""
    sync_profile_ids = [uid]
    shared_fields = {
        "label", "note", "custom_uid", "limit_bytes", "expires_at",
        "ip_limit", "speed_limit_bytes", "sub_id",
    }
    locked_inbound_fields = {"protocol", "port", "fingerprint", "alpn"}

    async with LINKS_LOCK:
        if uid not in LINKS:
            return None
        link = LINKS[uid]
        group_id = str(link.get("user_group_id") or uid)
        if (
            link.get("inbound_id") in BUILTIN_INBOUND_IDS
            and field in locked_inbound_fields
        ):
            raise ValueError("This profile is attached to a fixed, read-only Inbound.")

        if field == "custom_uid":
            custom_uid = re.sub(
                r"[\x00-\x1f\x7f]", "", str(value or "")
            ).strip()[:64]
            if custom_uid:
                duplicate = any(
                    str(other.get("custom_uid") or "").casefold() == custom_uid.casefold()
                    and str(other.get("user_group_id") or other_id) != group_id
                    for other_id, other in LINKS.items()
                )
                if duplicate:
                    raise ValueError("This Custom UID is already assigned to another user.")
            value = custom_uid

        link[field] = value
        profile_ids = [
            profile_id for profile_id, profile in LINKS.items()
            if str(profile.get("user_group_id") or profile_id) == group_id
        ]
        if field in shared_fields:
            for profile_id in profile_ids:
                if profile_id != uid:
                    LINKS[profile_id][field] = value
        sync_profile_ids = profile_ids or [uid]
        link = dict(LINKS[uid])

    log_activity("link", f'Config "{link.get("label", "?")}" updated: {field}', "info")
    await save_state()
    for profile_id in sync_profile_ids:
        await _sync_xray_link(profile_id)
    return link

async def reset_link_usage(uid: str) -> dict | None:
    """Reset a config usage counter."""
    async with LINKS_LOCK:
        if uid not in LINKS:
            return None
        LINKS[uid]["used_bytes"] = 0
        LINKS[uid]["up_bytes"] = 0
        LINKS[uid]["down_bytes"] = 0
        link = dict(LINKS[uid])
    log_activity("link", f'Config "{link.get("label", "?")}" usage reset', "info")
    await save_state()
    await _sync_xray_link(uid)
    return link

# ── Shared subscription-group helpers (web API and Telegram bot) ──
async def create_sub_group(name: str = "New Group", desc: str = "", password: str = "") -> tuple[str, dict]:
    name = (name or "New Group").strip()[:60]
    desc = (desc or "").strip()[:200]
    password = (password or "").strip()
    sub_id = generate_uuid()
    uuid_key = secrets.token_urlsafe(16)
    async with SUBS_LOCK:
        SUBS[sub_id] = {
            "name": name,
            "desc": desc,
            "password_hash": hash_password(password) if password else None,
            "uuid_key": uuid_key,
            "created_at": datetime.now().isoformat(),
            "link_ids": [],
        }
    await save_state()
    log_activity("sub", f'Group "{name}" created', "ok")
    return sub_id, SUBS[sub_id]

async def set_link_sub(uid: str, sub_id: str | None) -> bool:
    """Assign a config to a subscription group; sub_id=None removes the current assignment."""
    async with LINKS_LOCK:
        if uid not in LINKS:
            return False
        old_sub = LINKS[uid].get("sub_id")
        label = LINKS[uid].get("label", uid)
    if sub_id is not None:
        async with SUBS_LOCK:
            if sub_id not in SUBS:
                return False
    async with SUBS_LOCK:
        if old_sub and old_sub in SUBS:
            ids = SUBS[old_sub].get("link_ids", [])
            if uid in ids:
                ids.remove(uid)
        if sub_id and sub_id in SUBS:
            ids = SUBS[sub_id].setdefault("link_ids", [])
            if uid not in ids:
                ids.append(uid)
    async with LINKS_LOCK:
        if uid in LINKS:
            LINKS[uid]["sub_id"] = sub_id
    await save_state()
    log_activity("link", f'Config "{label}" {"added to group" if sub_id else "removed from group"}', "info")
    return True

async def remove_sub_group(sub_id: str) -> str | None:
    async with SUBS_LOCK:
        if sub_id not in SUBS:
            return None
        name = SUBS[sub_id].get("name", sub_id)
        del SUBS[sub_id]
    async with LINKS_LOCK:
        for link in LINKS.values():
            if link.get("sub_id") == sub_id:
                link["sub_id"] = None
    await save_state()
    log_activity("sub", f'Group "{name}" deleted', "warn")
    return name

# ── Link Management ───────────────────────────────────────────────────────────
@app.post("/api/links")
async def create_link(request: Request, _=Depends(require_auth)):
    body = await request.json()
    protocol = normalize_protocol(body.get("protocol") or DEFAULT_PROTOCOL)
    if protocol not in CREATABLE_PROTOCOLS:
        raise HTTPException(
            status_code=400,
            detail="New users can only use VLESS, VMess, Trojan or Shadowsocks over WebSocket.",
        )
    inbound_id = BUILTIN_INBOUND_BY_PROTOCOL.get(protocol)
    if not inbound_id:
        raise HTTPException(status_code=400, detail="A matching built-in Inbound is unavailable.")
    try:
        raw_client_uuid = str(body.get("client_uuid") or "").strip()
        client_uuid = normalize_client_uuid(raw_client_uuid) if raw_client_uuid else generate_uuid()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    async with LINKS_LOCK:
        if _client_uuid_conflicts(client_uuid, {inbound_id}):
            raise HTTPException(status_code=409, detail="This Client UUID is already used in the selected Inbound.")
    try:
        lv = float(body.get("limit_value") or 0)
        lu = body.get("limit_unit") or "GB"
        limit_bytes = 0 if lv <= 0 else parse_size_to_bytes(lv, lu)
        exp_days = int(body.get("expires_days") or 0)
        if min(lv, exp_days) < 0:
            raise ValueError("quota or expiry cannot be negative")
        expires_at = (datetime.now() + timedelta(days=exp_days)).isoformat() if exp_days > 0 else None
        port = int(body.get("port") or DEFAULT_PORT)
        ip_limit = int(body.get("ip_limit") or 0)
        sv = float(body.get("speed_limit_value") or 0)
        su = body.get("speed_limit_unit") or "MBIT"
        if min(port, ip_limit, sv) < 0:
            raise ValueError("port, IP limit or speed cannot be negative")
        speed_limit_bytes = 0 if sv <= 0 else parse_speed_to_bytes(sv, su)
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="Invalid quota, expiry, port, IP or speed value.")

    sub_token_raw = str(body.get("sub_token") or "").strip()
    ok, result = normalize_sub_token(sub_token_raw)
    if not ok:
        raise HTTPException(status_code=400, detail=result)
    sub_token = result

    try:
        uid, link = await make_link(
            label=body.get("label") or "New Link",
            limit_bytes=limit_bytes,
            expires_at=expires_at,
            note=body.get("note") or "",
            sub_id=body.get("sub_id") or None,
            protocol=protocol,
            fingerprint=body.get("fingerprint") or DEFAULT_FINGERPRINT,
            alpn=body.get("alpn") or "",
            port=port,
            ip_limit=ip_limit,
            speed_limit_bytes=speed_limit_bytes,
            sub_token=sub_token,
            inbound_id=inbound_id,
            user_group_id=generate_uuid(),
            client_uuid=client_uuid,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    host = get_host(request)
    scheme = get_scheme(request)
    sub_slug = sub_token if sub_token else uid
    client_link = vless_link_for_link(link, uid, host)
    return {
        "uuid": uid,
        **link,
        "expired": False,
        "client_link": client_link,
        "vless_link": client_link,
        "sub_url": f"{get_public_origin(request)}/sub/{sub_slug}",
    }

@app.get("/api/links")
async def list_links(request: Request, _=Depends(require_auth)):
    host = get_host(request)
    scheme = get_scheme(request)
    public_origin = get_public_origin(request)
    async with LINKS_LOCK:
        snap = dict(LINKS)
    result = []
    for uid, d in snap.items():
        proto = d.get("protocol", DEFAULT_PROTOCOL)
        tok = (d.get("sub_token") or "").strip()
        sub_slug = tok if tok else str(d.get("user_group_id") or uid)
        result.append({
            "uuid": uid,
            **d,
            "protocol": proto,
            "expired": is_link_expired(d),
            "client_link": vless_link_for_link(d, uid, host),
            "vless_link": vless_link_for_link(d, uid, host),  # backwards-compatible alias
            "sub_url": f"{public_origin}/sub/{sub_slug}",
            "connected_ips": len(unique_ips_for_uuid(uid)),
        })
    result.sort(key=lambda x: x["created_at"], reverse=True)
    return {"links": result}

@app.patch("/api/links/{uid}")
async def update_link(uid: str, request: Request, _=Depends(require_auth)):
    body = await request.json()
    sync_profile_ids = [uid]
    old_sub_by_profile: dict[str, str | None] = {}
    new_sub = "UNCHANGED"
    async with LINKS_LOCK:
        if uid not in LINKS:
            raise HTTPException(status_code=404, detail="link not found")
        link = LINKS[uid]
        old_sub = link.get("sub_id")
        label = link.get("label")
        group_id = str(link.get("user_group_id") or uid)
        group_profiles = {
            profile_id: profile
            for profile_id, profile in LINKS.items()
            if str(profile.get("user_group_id") or profile_id) == group_id
        }
        old_sub_by_profile = {
            profile_id: profile.get("sub_id")
            for profile_id, profile in group_profiles.items()
        }
        sync_profile_ids = list(group_profiles) or [uid]
        # Protocol/transport and listener-level TLS options belong to the
        # selected inbound. Users may only change their own quotas and limits.
        if link.get("inbound_id") and any(
            key in body for key in ("protocol", "port", "fingerprint", "alpn")
        ):
            raise HTTPException(
                status_code=403,
                detail="Protocol, transport, public port, fingerprint and ALPN are fixed by the selected Inbound.",
            )
        if "active" in body:
            link["active"] = bool(body["active"])
            log_activity("link", f'Config "{label}" {"enabled" if link["active"] else "disabled"}', "ok" if link["active"] else "warn")
        if "protocol" in body:
            new_proto = normalize_protocol(body.get("protocol"))
            link["protocol"] = new_proto
            if split_protocol(new_proto)[0] == "trojan" and not link.get("password"):
                link["password"] = generate_trojan_password()

        if "label" in body:
            link["label"] = str(body["label"])[:60]
        if "note" in body:
            link["note"] = str(body["note"])[:200]
        if "client_uuid" in body:
            try:
                candidate_client_id = normalize_client_uuid(body.get("client_uuid") or "") or generate_uuid()
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            inbound_ids = {
                str(profile.get("inbound_id") or "")
                for profile in group_profiles.values()
                if profile.get("inbound_id")
            }
            if _client_uuid_conflicts(candidate_client_id, inbound_ids, ignore_user_group=group_id):
                raise HTTPException(status_code=409, detail="This Client ID is already used by another User in one of the selected Inbounds.")
            for profile in group_profiles.values():
                profile["client_uuid"] = candidate_client_id
                family, _transport = split_protocol(profile.get("protocol"))
                if family == "trojan":
                    profile["password"] = candidate_client_id
                elif family == "shadowsocks":
                    profile["ss_password"] = candidate_client_id
            link = LINKS[uid]
        if "reset_usage" in body and body["reset_usage"]:
            link["used_bytes"] = 0
            link["up_bytes"] = 0
            link["down_bytes"] = 0
            log_activity("link", f'Config "{label}" usage reset', "info")
        if "limit_value" in body:
            lv = float(body.get("limit_value") or 0)
            lu = body.get("limit_unit") or "GB"
            link["limit_bytes"] = 0 if lv <= 0 else parse_size_to_bytes(lv, lu)
        if "expires_days" in body:
            ed = int(body["expires_days"] or 0)
            link["expires_at"] = (datetime.now() + timedelta(days=ed)).isoformat() if ed > 0 else None
        if "fingerprint" in body:
            fp = str(body.get("fingerprint") or DEFAULT_FINGERPRINT).strip().lower()
            link["fingerprint"] = fp if fp in FINGERPRINTS else DEFAULT_FINGERPRINT
        if "alpn" in body:
            link["alpn"] = str(body.get("alpn") or "").strip()[:100]
        if "port" in body:
            try:
                p = int(body.get("port") or DEFAULT_PORT)
            except (TypeError, ValueError):
                p = DEFAULT_PORT
            link["port"] = p if (MIN_PORT <= p <= MAX_PORT) else DEFAULT_PORT
        if "ip_limit" in body:
            try:
                il = int(body.get("ip_limit") or 0)
            except (TypeError, ValueError):
                il = 0
            link["ip_limit"] = max(0, il)
        if "speed_limit_value" in body:
            try:
                speed_value = float(body.get("speed_limit_value") or 0)
                speed_unit = str(body.get("speed_limit_unit") or "MBIT").upper()
                if speed_value < 0:
                    raise ValueError("speed cannot be negative")
            except (TypeError, ValueError):
                raise HTTPException(status_code=400, detail="Speed limit must be a valid non-negative number")
            link["speed_limit_bytes"] = parse_speed_to_bytes(speed_value, speed_unit) if speed_value > 0 else 0
        if "sub_token" in body:
            ok, result = normalize_sub_token(str(body.get("sub_token") or ""), ignore_uid=uid)
            if not ok:
                raise HTTPException(status_code=400, detail=result)
            link["sub_token"] = result
            log_activity("link", f'Sub Token for config "{link["label"]}" set: {result or "cleared"}', "info")
        if any(k in body for k in ("protocol", "label", "note", "client_uuid", "limit_value", "expires_days", "fingerprint", "alpn", "port", "ip_limit", "speed_limit_value", "sub_token")):
            log_activity("link", f'Config "{link["label"]}" updated', "info")
        new_sub = body.get("sub_id", "UNCHANGED")
        if new_sub != "UNCHANGED":
            link["sub_id"] = new_sub or None

        # Shared identity and policy settings belong to the logical user, so
        # keep each protocol profile consistent. Activity and traffic counters
        # remain per-profile.
        shared_field_triggers = {
            "active": "active",
            "label": "label",
            "note": "note",
            "client_uuid": "client_uuid",
            "sub_token": "sub_token",
            "limit_bytes": "limit_value",
            "expires_at": "expires_days",
            "ip_limit": "ip_limit",
            "speed_limit_bytes": "speed_limit_value",
        }
        shared_updates = {
            field: link.get(field)
            for field, trigger in shared_field_triggers.items()
            if trigger in body
        }
        if new_sub != "UNCHANGED":
            shared_updates["sub_id"] = link.get("sub_id")
        if shared_updates:
            for profile_id, profile in group_profiles.items():
                if profile_id != uid:
                    profile.update(shared_updates)
        if body.get("reset_usage"):
            for profile in group_profiles.values():
                profile["used_bytes"] = 0
                profile["up_bytes"] = 0
                profile["down_bytes"] = 0

    if new_sub != "UNCHANGED":
        async with SUBS_LOCK:
            for profile_id, previous_sub in old_sub_by_profile.items():
                if previous_sub and previous_sub in SUBS:
                    ids = SUBS[previous_sub].get("link_ids", [])
                    if profile_id in ids:
                        ids.remove(profile_id)
            if new_sub and new_sub in SUBS:
                ids = SUBS[new_sub].setdefault("link_ids", [])
                for profile_id in old_sub_by_profile:
                    if profile_id not in ids:
                        ids.append(profile_id)

    await save_state()
    for profile_id in sync_profile_ids:
        await _sync_xray_link(profile_id)
    if webproxy_native_enabled() and not _native_webproxy_user_allowed(group_id):
        await _drop_native_webproxy_user(group_id, "user_policy_changed")
    return {"ok": True}

@app.delete("/api/links/{uid}")
async def delete_link(uid: str, _=Depends(require_auth)):
    async with LINKS_LOCK:
        link = LINKS.get(uid)
        if link is None:
            raise HTTPException(status_code=404, detail="link not found")
        group_id = str(link.get("user_group_id") or uid)
        group_profiles = [
            profile_id for profile_id, profile in LINKS.items()
            if str(profile.get("user_group_id") or profile_id) == group_id
        ]
        if link.get("inbound_id") and len(group_profiles) <= 1:
            raise HTTPException(
                status_code=409,
                detail="A logical user must retain at least one Inbound. Delete the complete User instead.",
            )
    label = await remove_link(uid)
    if label is None:
        raise HTTPException(status_code=404, detail="link not found")
    return {"ok": True, "deleted": uid}


# ── Inbounds / Users API (backward-compatible facade over existing links) ────
@app.get("/api/inbounds")
async def list_inbounds(request: Request, _=Depends(require_auth)):
    """Return the four Xray Inbounds plus the system-managed Telegram WEB proxy."""
    async with INBOUNDS_LOCK:
        inbound_snapshot = {key: dict(value) for key, value in INBOUNDS.items()}
    async with LINKS_LOCK:
        user_snapshot = [dict(value) for value in LINKS.values()]

    host = get_host(request)
    result = []
    for inbound_id in BUILTIN_INBOUND_IDS:
        inbound = inbound_snapshot.get(inbound_id)
        if not inbound:
            continue
        linked = []
        for user in user_snapshot:
            if user.get("inbound_id") == inbound_id:
                user_view = dict(user)
                user_view["is_allowed"] = is_link_allowed(user)
                linked.append(user_view)
        item = public_inbound(inbound, linked)
        item["public_host"] = host
        item["public_port"] = int(inbound.get("port") or DEFAULT_PORT)
        item["public_endpoint"] = f"{host}:{int(inbound.get('port') or DEFAULT_PORT)}"
        result.append(item)

    async with WEBPROXY_ASSIGNMENTS_LOCK:
        webproxy_assignments = {key: dict(value) for key, value in WEBPROXY_ASSIGNMENTS.items()}
    webproxy_inbound = inbound_snapshot.get(WEBPROXY_INBOUND_ID) or {
        "id": WEBPROXY_INBOUND_ID, "remark": "Telegram Web Proxy", "enabled": True,
    }
    webproxy_users = []
    for user_id, assignment in webproxy_assignments.items():
        group_profiles = [
            user for user in user_snapshot
            if str(user.get("user_group_id") or user.get("uuid") or "") == str(user_id)
        ]
        if not group_profiles:
            continue
        label = str(assignment.get("label") or group_profiles[0].get("label") or "User")
        webproxy_users.append({
            "user_id": str(user_id),
            "label": label,
            "active": any(is_link_allowed(user) for user in group_profiles),
        })
    webproxy_users.sort(key=lambda item: item["label"].casefold())
    hostname = webproxy_public_hostname()
    configured = webproxy_runtime_configured()
    ready = await webproxy_runtime_ready() if configured else False
    desired_enabled = bool(webproxy_inbound.get("enabled", True))
    webproxy_active = desired_enabled and configured and ready
    internal_port = (
        int(os.environ.get("WEBPROXY_APP_PORT", "8100") or 8100)
        if webproxy_native_enabled()
        else int(os.environ.get("WEBPROXY_RELAY_PORT", "8080") or 8080)
    )
    result.append({
        **webproxy_inbound,
        "id": WEBPROXY_INBOUND_ID,
        "remark": "Telegram Web Proxy",
        "protocol": "telegram-webproxy",
        "family": "telegram",
        "transport": "TLS + WebSocket",
        "security": "TLS",
        "domain": hostname,
        "public_host": hostname,
        "public_port": 443,
        "internal_port": internal_port,
        "bridge_url": f"https://{hostname}/" if hostname else "",
        "configured": configured,
        "ready": ready,
        "enabled": desired_enabled,
        "active": webproxy_active,
        "status": (
            "Backend ready" if webproxy_active and webproxy_native_enabled()
            else "Active" if webproxy_active
            else "Disabled" if not desired_enabled
            else "Offline" if configured
            else "Not configured"
        ),
        "runtime_health": (
            "Local MTProxy stats API and TCP listener are reachable; a real Telegram client-to-DC session is not verified."
            if webproxy_native_enabled()
            else "The official Telegram WEB relay readiness endpoint is responding."
        ),
        "assigned_users": webproxy_users,
        "users_count": len(webproxy_users),
        "active_users": sum(1 for user in webproxy_users if user["active"]),
        "readonly": True,
        "managed_by_system": True,
        "runtime_mode": "fastapi-native-mtproxy-bridge" if webproxy_native_enabled() else "telegram-tproxy-server",
        "runtime_note": (
            "In-process FastAPI relay with per-user secret translation and one private MTProxy backend."
            if webproxy_native_enabled()
            else "Official Telegram WEB relay with a private MTProxy backend. Its profile is separate from Xray subscriptions."
        ),
    })

    return {
        "inbounds": result,
        "supported_protocols": [item.get("protocol") for item in result],
        "httpupgrade_available": False,
        "readonly": True,
    }


@app.post("/api/inbounds")
async def create_inbound(request: Request, _=Depends(require_auth)):
    raise HTTPException(
        status_code=403,
        detail="Inbound profiles are system-managed. Creating new Inbounds is disabled.",
    )


@app.patch("/api/inbounds/{inbound_id}")
async def update_inbound(inbound_id: str, request: Request, _=Depends(require_auth)):
    if inbound_id != WEBPROXY_INBOUND_ID:
        raise HTTPException(
            status_code=403,
            detail="The four Xray Inbounds are read-only and cannot be edited.",
        )
    body = await request.json()
    enabled = bool(body.get("enabled"))
    if enabled and not webproxy_runtime_configured():
        raise HTTPException(
            status_code=503,
            detail="Set WEBPROXY_ENABLED=1 and WEBPROXY_PUBLIC_HOSTNAME before enabling Telegram Web Proxy.",
        )
    async with INBOUNDS_LOCK:
        inbound = INBOUNDS.get(WEBPROXY_INBOUND_ID)
        if not inbound:
            raise HTTPException(status_code=404, detail="Telegram Web Proxy Inbound not found.")
        previous_enabled = bool(inbound.get("enabled", True))
        inbound["enabled"] = enabled
        inbound["updated_at"] = datetime.now().astimezone().isoformat()
    await save_state()
    try:
        if webproxy_runtime_configured() and await webproxy_runtime_ready():
            await sync_webproxy_profile_file(reload_runtime=True)
        elif enabled:
            raise RuntimeError("Telegram Web Proxy relay is not ready.")
        if webproxy_native_enabled() and not enabled and NATIVE_TWP_REGISTRY is not None:
            for active_user_id in await NATIVE_TWP_REGISTRY.users():
                await _drop_native_webproxy_user(active_user_id, "webproxy_inbound_disabled")
    except Exception as exc:
        async with INBOUNDS_LOCK:
            INBOUNDS[WEBPROXY_INBOUND_ID]["enabled"] = previous_enabled
        await save_state()
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    log_activity("system", f"Telegram Web Proxy Inbound {'enabled' if enabled else 'disabled'}", "ok")
    return {"ok": True, "enabled": enabled}


@app.delete("/api/inbounds/{inbound_id}")
async def delete_inbound(inbound_id: str, _=Depends(require_auth)):
    raise HTTPException(
        status_code=403,
        detail="The four built-in Inbounds are protected and cannot be deleted.",
    )


@app.get("/api/users")
async def list_users(request: Request, _=Depends(require_auth)):
    links_response = await list_links(request, _)
    async with INBOUNDS_LOCK:
        inbound_snapshot = {key: dict(value) for key, value in INBOUNDS.items()}

    async with WEBPROXY_ASSIGNMENTS_LOCK:
        webproxy_assigned_groups = set(WEBPROXY_ASSIGNMENTS)
    users = []
    for link in links_response.get("links", []):
        inbound_id = str(link.get("inbound_id") or "")
        inbound = inbound_snapshot.get(inbound_id)
        group_id = str(link.get("user_group_id") or link.get("uuid") or "")
        users.append({
            **link,
            "profile_id": link["uuid"],
            "user_id": group_id,
            "user_group_id": group_id,
            "email": link.get("label") or "",
            "allowed": is_link_allowed(link),
            "inbound": dict(inbound) if inbound else None,
        })
    grouped_profiles: dict[str, list[dict]] = {}
    for item in users:
        grouped_profiles.setdefault(item["user_id"], []).append(item)
    for profiles in grouped_profiles.values():
        profile_ids = {profile["uuid"] for profile in profiles}
        used_total = sum(max(0, int(profile.get("used_bytes", 0) or 0)) for profile in profiles)
        connected_user_ips = {
            str(connection.get("ip"))
            for connection in connections.values()
            if str(connection.get("uuid") or "") in profile_ids and connection.get("ip")
        }
        first = profiles[0]
        for profile in profiles:
            profile["user_used_bytes"] = used_total
            profile["user_limit_bytes"] = int(first.get("limit_bytes", 0) or 0)
            profile["user_connected_ips"] = len(connected_user_ips)
            profile["user_profile_count"] = len(profiles)
            profile["user_sub_token"] = str(first.get("sub_token") or "")
            profile["webproxy_assigned"] = str(profile.get("user_id") or "") in webproxy_assigned_groups
    group_count = len(grouped_profiles)
    return {"users": users, "count": group_count, "profiles_count": len(users)}


def _parse_selected_inbound_ids(body: dict) -> list[str]:
    raw = body.get("inbound_ids")
    if raw is None:
        raw = [body.get("inbound_id")] if body.get("inbound_id") else []
    elif isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, list):
        raise HTTPException(status_code=400, detail="inbound_ids must be an array.")

    selected = []
    for value in raw:
        inbound_id = str(value or "").strip()
        if not inbound_id:
            continue
        if inbound_id not in selected:
            selected.append(inbound_id)
    if not selected:
        raise HTTPException(status_code=400, detail="Select at least one Inbound.")
    if any(item not in BUILTIN_INBOUND_IDS for item in selected):
        raise HTTPException(status_code=400, detail="Only the four built-in Inbounds can be assigned to users.")
    return selected


async def _load_selected_builtin_inbounds(inbound_ids: list[str]) -> list[dict]:
    async with INBOUNDS_LOCK:
        selected = [dict(INBOUNDS.get(inbound_id) or {}) for inbound_id in inbound_ids]
    missing = [
        inbound_id for inbound_id, inbound in zip(inbound_ids, selected)
        if not inbound or not inbound.get("readonly") or inbound.get("source") != "builtin"
    ]
    if missing:
        raise HTTPException(status_code=409, detail="One or more built-in Inbounds are unavailable.")
    if any(not item.get("enabled", True) for item in selected):
        raise HTTPException(status_code=409, detail="One or more selected Inbounds are disabled.")
    return selected


def _profile_view(uid: str, link: dict, inbound: dict | None, host: str, scheme: str, public_origin: str | None = None) -> dict:
    token = (link.get("sub_token") or "").strip()
    group_id = str(link.get("user_group_id") or uid)
    sub_slug = token or group_id
    url_origin = public_origin or f"{scheme}://{host}"
    return {
        **link,
        "uuid": uid,
        "profile_id": uid,
        "user_id": str(link.get("user_group_id") or uid),
        "user_group_id": str(link.get("user_group_id") or uid),
        "email": link.get("label") or "",
        "expired": is_link_expired(link),
        "allowed": is_link_allowed(link),
        "inbound": dict(inbound) if inbound else None,
        "client_link": vless_link_for_link(link, uid, host),
        "vless_link": vless_link_for_link(link, uid, host),  # backwards-compatible alias
        "sub_url": f"{url_origin}/sub/{sub_slug}",
    }


@app.post("/api/users")
async def create_user(request: Request, _=Depends(require_auth)):
    body = await request.json()
    inbound_ids = _parse_selected_inbound_ids(body)
    selected_inbounds = await _load_selected_builtin_inbounds(inbound_ids)
    webproxy_selected = bool(body.get("webproxy_enabled"))
    if webproxy_selected:
        async with INBOUNDS_LOCK:
            webproxy_inbound = dict(INBOUNDS.get(WEBPROXY_INBOUND_ID) or {})
        if not webproxy_inbound or not webproxy_inbound.get("enabled", True):
            raise HTTPException(status_code=409, detail="Telegram Web Proxy Inbound is disabled.")
        if not webproxy_runtime_configured() or not await webproxy_runtime_ready():
            raise HTTPException(status_code=503, detail="Telegram Web Proxy relay is not configured or ready.")

    try:
        limit_value = float(body.get("limit_value") or 0)
        expires_days = int(body.get("expires_days") or 0)
        ip_limit = int(body.get("ip_limit") or 0)
        speed_value = float(body.get("speed_limit_value") or 0)
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="Quota, expiry, IP limit and speed must be valid numbers")
    if min(limit_value, expires_days, ip_limit, speed_value) < 0:
        raise HTTPException(status_code=400, detail="Limits cannot be negative")

    limit_unit = str(body.get("limit_unit") or "GB").upper()
    speed_unit = str(body.get("speed_limit_unit") or "MBIT").upper()
    limit_bytes = parse_size_to_bytes(limit_value, limit_unit) if limit_value > 0 else 0
    speed_limit_bytes = parse_speed_to_bytes(speed_value, speed_unit) if speed_value > 0 else 0
    expires_at = (
        (datetime.now() + timedelta(days=expires_days)).isoformat()
        if expires_days > 0 else None
    )

    label = str(body.get("email") or body.get("name") or "").strip()[:60]
    if not label:
        label = "user-" + secrets.token_hex(4)
    try:
        raw_client_uuid = str(body.get("client_uuid") or "").strip()
        client_uuid = normalize_client_uuid(raw_client_uuid) if raw_client_uuid else generate_uuid()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    async with LINKS_LOCK:
        if _client_uuid_conflicts(client_uuid, set(inbound_ids)):
            raise HTTPException(
                status_code=409,
                detail="This Client UUID is already used by another User in one of the selected Inbounds.",
            )

    sub_token_raw = str(body.get("sub_token") or "").strip()
    token_ok, token_result = normalize_sub_token(sub_token_raw)
    if not token_ok:
        raise HTTPException(status_code=400, detail=token_result)

    user_group_id = generate_uuid()
    created_ids = []
    profiles = []
    host = get_host(request)
    scheme = get_scheme(request)
    try:
        for index, inbound in enumerate(selected_inbounds):
            # The logical User has one Sub Token shared by every protocol profile.
            profile_token = token_result
            uid, link = await make_link(
                label=label,
                limit_bytes=limit_bytes,
                expires_at=expires_at,
                note=str(body.get("note") or ""),
                sub_id=str(body.get("sub_id") or "") or None,
                protocol=inbound["protocol"],
                fingerprint=inbound.get("fingerprint") or DEFAULT_FINGERPRINT,
                alpn=inbound.get("alpn") or "",
                port=int(inbound.get("port") or DEFAULT_PORT),
                ip_limit=ip_limit,
                speed_limit_bytes=speed_limit_bytes,
                sub_token=profile_token,
                inbound_id=inbound["id"],
                user_group_id=user_group_id,
                client_uuid=client_uuid,
            )
            created_ids.append(uid)
            profiles.append(_profile_view(uid, dict(link), inbound, host, scheme, get_public_origin(request)))
        if webproxy_selected:
            await _set_user_webproxy_assignment(user_group_id, True)
    except Exception as exc:
        for created_id in created_ids:
            await remove_link(created_id)
        if isinstance(exc, HTTPException):
            raise
        if isinstance(exc, ValueError):
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        logger.exception("Could not create all profiles for user %s", user_group_id)
        raise HTTPException(status_code=503, detail="Could not create all selected user profiles.") from exc

    first = profiles[0]
    return {
        **first,
        "user_id": user_group_id,
        "user_group_id": user_group_id,
        "email": label,
        "client_uuid": client_uuid,
        "profile_count": len(profiles),
        "profiles": profiles,
    }


@app.post("/api/users/{user_id}/inbounds")
async def add_user_inbounds(user_id: str, request: Request, _=Depends(require_auth)):
    body = await request.json()
    inbound_ids = _parse_selected_inbound_ids(body)
    selected_inbounds = await _load_selected_builtin_inbounds(inbound_ids)

    async with LINKS_LOCK:
        existing = {
            uid: dict(link) for uid, link in LINKS.items()
            if str(link.get("user_group_id") or uid) == user_id
        }
    if not existing:
        raise HTTPException(status_code=404, detail="User not found")
    assigned = {str(link.get("inbound_id") or "") for link in existing.values()}
    duplicates = [inbound_id for inbound_id in inbound_ids if inbound_id in assigned]
    if duplicates:
        raise HTTPException(status_code=409, detail="This user already has one or more selected Inbounds.")

    base_uid, base = next(iter(existing.items()))
    raw_client_uuid = str(base.get("client_uuid") or "").strip()
    try:
        # Legacy Users created before Client UUID support keep their existing
        # credentials. A newly added legacy profile gets its own generated UUID.
        client_uuid = normalize_client_uuid(raw_client_uuid) if raw_client_uuid else None
    except ValueError:
        client_uuid = None
    if client_uuid:
        async with LINKS_LOCK:
            if _client_uuid_conflicts(client_uuid, set(inbound_ids), ignore_user_group=user_id):
                raise HTTPException(
                    status_code=409,
                    detail="This Client UUID is already used by another User in one of the selected Inbounds.",
                )
    host = get_host(request)
    scheme = get_scheme(request)
    created_ids = []
    profiles = []
    try:
        for inbound in selected_inbounds:
            uid, link = await make_link(
                label=base.get("label") or "User",
                limit_bytes=int(base.get("limit_bytes", 0) or 0),
                expires_at=base.get("expires_at"),
                note=base.get("note") or "",
                sub_id=base.get("sub_id"),
                protocol=inbound["protocol"],
                fingerprint=inbound.get("fingerprint") or DEFAULT_FINGERPRINT,
                alpn=inbound.get("alpn") or "",
                port=int(inbound.get("port") or DEFAULT_PORT),
                ip_limit=int(base.get("ip_limit", 0) or 0),
                speed_limit_bytes=int(base.get("speed_limit_bytes", 0) or 0),
                sub_token=base.get("sub_token") or "",
                inbound_id=inbound["id"],
                user_group_id=user_id,
                client_uuid=client_uuid,
            )
            created_ids.append(uid)
            profiles.append(_profile_view(uid, dict(link), inbound, host, scheme, get_public_origin(request)))
    except Exception as exc:
        for created_id in created_ids:
            await remove_link(created_id)
        logger.exception("Could not add Inbounds to user %s", user_id)
        raise HTTPException(status_code=503, detail="Could not add the selected Inbounds.") from exc

    return {"ok": True, "user_id": user_id, "profiles": profiles}


@app.delete("/api/users/{user_id}/inbounds/{inbound_id}")
async def remove_user_inbound(user_id: str, inbound_id: str, _=Depends(require_auth)):
    async with LINKS_LOCK:
        matches = [
            uid for uid, link in LINKS.items()
            if str(link.get("user_group_id") or uid) == user_id
            and str(link.get("inbound_id") or "") == inbound_id
        ]
        group_ids = [
            uid for uid, link in LINKS.items()
            if str(link.get("user_group_id") or uid) == user_id
        ]
    if not matches:
        raise HTTPException(status_code=404, detail="User Inbound not found")
    if len(group_ids) <= 1:
        raise HTTPException(status_code=409, detail="A user must keep at least one Inbound. Delete the user to remove the final profile.")
    for uid in matches:
        await remove_link(uid)
    return {"ok": True, "user_id": user_id, "removed_inbound": inbound_id}


@app.post("/api/users/{user_id}/webproxy")
async def assign_user_webproxy(user_id: str, _=Depends(require_auth)):
    await _set_user_webproxy_assignment(user_id, True)
    return {"ok": True, "assigned": True, "user_id": user_id}


@app.delete("/api/users/{user_id}/webproxy")
async def remove_user_webproxy(user_id: str, _=Depends(require_auth)):
    await _set_user_webproxy_assignment(user_id, False)
    return {"ok": True, "assigned": False, "user_id": user_id}


@app.get("/api/users/{user_id}/webproxy")
async def get_user_webproxy(user_id: str, _=Depends(require_auth)):
    async with LINKS_LOCK:
        user_profiles = [
            dict(link) for uid, link in LINKS.items()
            if str(link.get("user_group_id") or uid) == user_id
        ]
    if not user_profiles:
        raise HTTPException(status_code=404, detail="User not found.")
    async with WEBPROXY_ASSIGNMENTS_LOCK:
        assignment = dict(WEBPROXY_ASSIGNMENTS.get(user_id) or {})
    if not assignment:
        raise HTTPException(status_code=404, detail="Telegram Web Proxy is not assigned to this User.")
    async with INBOUNDS_LOCK:
        inbound_enabled = bool((INBOUNDS.get(WEBPROXY_INBOUND_ID) or {}).get("enabled", True))
    if not inbound_enabled or not webproxy_runtime_configured() or not await webproxy_runtime_ready():
        raise HTTPException(status_code=503, detail="Telegram Web Proxy is disabled or not ready.")
    if not any(is_link_allowed(link) for link in user_profiles):
        raise HTTPException(status_code=403, detail="This User account is inactive or expired.")
    hostname = webproxy_public_hostname()
    link = build_webproxy_link(hostname, str(assignment.get("secret") or ""))
    return {
        "ok": True,
        "protocol": "Telegram Web Proxy",
        "transport": "TLS + WebSocket",
        "domain": hostname,
        "public_port": 443,
        "bridge_url": f"https://{hostname}/",
        "link": link,
    }


@app.patch("/api/users/{user_id}")
async def update_user(user_id: str, request: Request, token=Depends(require_auth)):
    """Update shared settings and optional WEB Proxy assignment in one save."""
    body = await request.json()
    async with LINKS_LOCK:
        profile_ids = [
            uid for uid, link in LINKS.items()
            if str(link.get("user_group_id") or uid) == user_id
        ]
    if not profile_ids and user_id in LINKS:
        profile_ids = [user_id]
    if not profile_ids:
        raise HTTPException(status_code=404, detail="User not found")

    # update_link propagates shared settings to all profiles in the group,
    # while activity and traffic counters remain per-profile.
    result = await update_link(profile_ids[0], request, token)

    async with WEBPROXY_ASSIGNMENTS_LOCK:
        has_webproxy = user_id in WEBPROXY_ASSIGNMENTS

    if "webproxy_enabled" in body:
        desired_webproxy = bool(body.get("webproxy_enabled"))
        if desired_webproxy != has_webproxy:
            await _set_user_webproxy_assignment(user_id, desired_webproxy)
        elif has_webproxy and webproxy_runtime_configured():
            # Refresh the profile only when an assignment already exists; the
            # desired checkbox state is already satisfied.
            try:
                await sync_webproxy_profile_file(reload_runtime=True)
            except Exception as exc:
                raise HTTPException(status_code=503, detail=str(exc)) from exc
    elif has_webproxy and webproxy_runtime_configured():
        # Backwards compatibility for older clients that do not send the
        # combined webproxy_enabled field.
        try:
            await sync_webproxy_profile_file(reload_runtime=True)
        except Exception as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
    return result


@app.delete("/api/users/{user_id}")
async def delete_user(user_id: str, token=Depends(require_auth)):
    async with LINKS_LOCK:
        profile_ids = [
            uid for uid, link in LINKS.items()
            if str(link.get("user_group_id") or uid) == user_id
        ]
    if not profile_ids and user_id in LINKS:
        profile_ids = [user_id]
    if not profile_ids:
        raise HTTPException(status_code=404, detail="user not found")
    async with WEBPROXY_ASSIGNMENTS_LOCK:
        has_webproxy = user_id in WEBPROXY_ASSIGNMENTS
    if has_webproxy:
        await _set_user_webproxy_assignment(user_id, False)
    for uid in profile_ids:
        await remove_link(uid)
    return {"ok": True, "deleted_user": user_id, "deleted_profiles": len(profile_ids)}


# ══════════════════════════════════════════════════════════════════════════════
# VLESS / VMess / Trojan WebSocket Relay
# ══════════════════════════════════════════════════════════════════════════════

def _register_ws_route():
    from relay_vless import websocket_tunnel
    from relay_vmess import websocket_tunnel_vmess
    from relay_trojan import handle_trojan_ws

    app.add_api_websocket_route("/ws/{uuid}", websocket_tunnel)

    async def vmess_websocket(websocket: WebSocket, uuid: str):
        manager = XRAY_MANAGER
        if manager is not None and manager.running:
            from relay_xray import websocket_tunnel_xray
            await websocket_tunnel_xray(websocket, uuid, "vmess")
            return
        await websocket_tunnel_vmess(websocket, uuid)

    async def shadowsocks_websocket(websocket: WebSocket, uuid: str):
        manager = XRAY_MANAGER
        if manager is not None and manager.running:
            from relay_xray import websocket_tunnel_xray
            await websocket_tunnel_xray(websocket, uuid, "shadowsocks")
            return
        await websocket.close(code=1011, reason="Shadowsocks Xray runtime unavailable")

    async def trojan_websocket(websocket: WebSocket, uuid: str):
        manager = XRAY_MANAGER
        if manager is not None and manager.running:
            from relay_xray import websocket_tunnel_xray
            await websocket_tunnel_xray(websocket, uuid, "trojan")
            return
        # Backward-compatible fallback for local development without Xray Core.
        await handle_trojan_ws(
            websocket,
            uuid,
            find_link_by_key,
            is_ip_allowed,
            LINKS_LOCK,
        )

    app.add_api_websocket_route("/vmess/{uuid}", vmess_websocket)
    app.add_api_websocket_route("/trojan/{uuid}", trojan_websocket)
    # New SIP002 links use the same public WebSocket path encoded in the
    # v2ray-plugin options. Keep the older path as a backwards-compatible alias.
    app.add_api_websocket_route("/ws/shadowsocks/{uuid}", shadowsocks_websocket)
    app.add_api_websocket_route("/shadowsocks/{uuid}", shadowsocks_websocket)

_register_ws_route()

# ══════════════════════════════════════════════════════════════════════════════
# XHTTP — Siz10a XHTTP transport
# ══════════════════════════════════════════════════════════════════════════════
from xhttp_siz10 import router as xhttp_router
app.include_router(xhttp_router)

# ══════════════════════════════════════════════════════════════════════════════
# Optional Telegram management bot (enabled when TELEGRAM_BOT_TOKEN is set)
# ══════════════════════════════════════════════════════════════════════════════
from telegram_bot import (
    start_bot as _tg_start_bot,
    stop_bot as _tg_stop_bot,
    is_running as _tg_is_running,
    validate_token as _tg_validate_token,
)

# ── Telegram bot management (from panel) ─────────────────────────
@app.get("/api/telegram")
async def get_telegram_config(_=Depends(require_auth)):
    """Return the current Telegram bot status and persisted settings."""
    token = TELEGRAM.get("bot_token", "")
    return {
        "bot_token": token,
        "admin_ids": TELEGRAM.get("admin_ids", ""),
        "enabled": bool(token),
        "running": _tg_is_running(),
        "has_token": bool(token),
    }

@app.post("/api/telegram")
async def save_telegram_config(request: Request, _=Depends(require_auth)):
    """Save the bot token and admin IDs, then restart the bot."""
    body = await request.json()
    new_token = str(body.get("bot_token") or "").strip()
    new_admins = str(body.get("admin_ids") or "").strip()

    if new_token:
        # Validate token before saving
        ok, username = await _tg_validate_token(new_token)
        if not ok:
            raise HTTPException(status_code=400, detail="Telegram bot token is invalid or could not connect to Telegram")
    else:
        username = None

    TELEGRAM["bot_token"] = new_token
    TELEGRAM["admin_ids"] = new_admins
    TELEGRAM["enabled"] = bool(new_token)

    await save_state()

    # Restart bot
    try:
        await _tg_stop_bot()
    except Exception:
        pass
    if TELEGRAM["enabled"]:
        await _tg_start_bot()

    log_activity(
        "system",
        f'Telegram bot {"enabled" if TELEGRAM["enabled"] else "disabled"}'
        + (f" (@{username})" if username else ""),
        "ok" if TELEGRAM["enabled"] else "warn",
    )

    return {
        "ok": True,
        "running": _tg_is_running(),
        "enabled": TELEGRAM["enabled"],
        "bot_username": username,
    }

@app.post("/api/telegram/stop")
async def stop_telegram_bot(_=Depends(require_auth)):
    """Stop the Telegram bot while keeping the saved token."""
    await _tg_stop_bot()
    log_activity("system", "Telegram bot stopped", "warn")
    return {"ok": True, "running": False}

@app.post("/api/telegram/test")
async def test_telegram_bot(request: Request, _=Depends(require_auth)):
    """Test the current Telegram bot token without saving changes."""
    body = await request.json()
    token = str(body.get("bot_token") or TELEGRAM.get("bot_token", "")).strip()
    if not token:
        raise HTTPException(status_code=400, detail="Enter the Telegram bot token")
    ok, username = await _tg_validate_token(token)
    if not ok:
        raise HTTPException(status_code=400, detail="Invalid token")
    return {"ok": True, "bot_username": username}

# ── HTTP Proxy ────────────────────────────────────────────────────────────────
_HOP = {"connection","keep-alive","proxy-authenticate","proxy-authorization",
        "te","trailers","transfer-encoding","upgrade","content-encoding","content-length"}

@app.api_route("/proxy/{target_url:path}", methods=["GET","POST","PUT","DELETE","PATCH","HEAD","OPTIONS"])
async def http_proxy(target_url: str, request: Request):
    if not target_url.startswith("http"):
        target_url = "https://" + target_url
    try:
        body = await request.body()
        headers = {k: v for k, v in request.headers.items() if k.lower() not in _HOP and k.lower() != "host"}
        resp = await http_client.request(method=request.method, url=target_url, headers=headers, content=body)
        stats["total_bytes"] += len(resp.content)
        stats["total_requests"] += 1
        hourly_traffic[now_ir().strftime("%H:00")] += len(resp.content)
        return Response(content=resp.content, status_code=resp.status_code,
                        headers={k: v for k, v in resp.headers.items() if k.lower() not in _HOP})
    except Exception as exc:
        stats["total_errors"] += 1
        error_logs.append({"error": str(exc), "url": target_url, "time": datetime.now().isoformat()})
        raise HTTPException(status_code=502, detail=f"Proxy error: {exc}")

# ── Public sub page ───────────────────────────────────────────────────────────
@app.get("/p/{uuid_key}", response_class=HTMLResponse)
async def public_sub_page(uuid_key: str, request: Request):
    import base64
    async with SUBS_LOCK:
        sub = next(({"sub_id": sid, **s} for sid, s in SUBS.items() if s.get("uuid_key") == uuid_key), None)
    if not sub:
        return HTMLResponse("<h2 style='font-family:sans-serif;padding:40px'>Group not found</h2>", status_code=404)

    # Client → base64 (all configs in the group)
    if not is_browser_request(request):
        # Password-protected groups require ?pw=XXXX
        if sub.get("password_hash"):
            pw = request.query_params.get("pw", "")
            if hash_password(pw) != sub["password_hash"]:
                raise HTTPException(status_code=403, detail="wrong password")

        host = get_host(request)
        link_ids = sub.get("link_ids", [])
        async with LINKS_LOCK:
            lines = []
            for lid in link_ids:
                link = LINKS.get(lid)
                if link and is_link_allowed(link):
                    lines.append(vless_link_for_link(link, lid, host))

        content = base64.b64encode("\n".join(lines).encode()).decode()
        return Response(
            content=content,
            media_type="text/plain",
            headers={
                "profile-title": quote(sub["name"]),
                "support-url": SUPPORT_URL,
                "profile-update-interval": "12",
            }
        )

    # 🌐 اگه از مرورگر اومد → UI
    from public_page import get_public_page_html
    return HTMLResponse(content=get_public_page_html(uuid_key))

@app.get("/api/public/sub/{uuid_key}")
async def public_sub_data(uuid_key: str, request: Request):
    # New logical User subscriptions take priority. The key can be the shared
    # Sub Token or (when no custom token is set) the logical user_group_id.
    async with LINKS_LOCK:
        user_uid, user_origin = find_link_by_key(uuid_key)
        if user_origin:
            user_group_id = str(user_origin.get("user_group_id") or user_uid)
            user_profiles = [
                (profile_id, dict(profile))
                for profile_id, profile in LINKS.items()
                if str(profile.get("user_group_id") or profile_id) == user_group_id
            ]
        else:
            user_profiles = []

    if user_origin and user_profiles:
        host = get_host(request)
        scheme = get_scheme(request)
        public_origin = get_public_origin(request)
        profile_ids = {profile_id for profile_id, _ in user_profiles}
        account_used = logical_user_used_bytes(user_origin)
        account_limit = int(user_origin.get("limit_bytes", 0) or 0)
        account_expiry = user_origin.get("expires_at")
        account_label = str(user_origin.get("label") or user_origin.get("email") or "User")
        account_note = str(user_origin.get("note") or "")
        sub_slug = (str(user_origin.get("sub_token") or "").strip()
                    or str(user_origin.get("user_group_id") or user_uid))
        active_connections = 0
        active_ips = set()
        links_out = []

        for profile_id, profile in user_profiles:
            allowed = is_link_allowed(profile)
            profile_connections = [
                connection for connection in connections.values()
                if str(connection.get("uuid") or "") == profile_id
            ]
            active_connections += len(profile_connections)
            active_ips.update(
                str(connection.get("ip"))
                for connection in profile_connections
                if connection.get("ip")
            )
            inbound_id = str(profile.get("inbound_id") or "")
            inbound = INBOUNDS.get(inbound_id) or {}
            inbound_name = str(inbound.get("remark") or inbound.get("name") or inbound_id or profile.get("protocol") or "Inbound")
            used = max(0, int(profile.get("used_bytes", 0) or 0))
            proto = profile.get("protocol", DEFAULT_PROTOCOL)
            client_link = vless_link_for_link(profile, profile_id, host)
            links_out.append({
                "uuid": profile_id,
                "label": inbound_name,
                "inbound_name": inbound_name,
                "active": allowed,
                "protocol": proto,
                "used_bytes": used,
                "used_fmt": fmt_bytes(used),
                # A logical User owns one quota. The public page reads the
                # aggregate quota from the account-level fields below.
                "limit_bytes": account_limit,
                "limit_fmt": "∞" if account_limit == 0 else fmt_bytes(account_limit),
                "expires_at": profile.get("expires_at"),
                "custom_uid": profile.get("custom_uid", ""),
                "client_link": client_link,
                "vless_link": client_link,
                "sub_url": f"{public_origin}/sub/{sub_slug}",
                "connections": len(profile_connections),
                "ip_limit": profile.get("ip_limit", 0),
                "speed_limit_bytes": profile.get("speed_limit_bytes", 0),
            })

        active_profiles = sum(1 for profile_id, profile in user_profiles if is_link_allowed(profile))
        return {
            "locked": False,
            "shared_user": True,
            "name": account_label,
            "desc": account_note,
            "sub_url": f"{public_origin}/sub/{sub_slug}",
            "active_connections": active_connections,
            "active_ips": len(active_ips),
            "active_profiles": active_profiles,
            "profile_count": len(user_profiles),
            "used_bytes": account_used,
            "total_used_fmt": fmt_bytes(account_used),
            "limit_bytes": account_limit,
            "limit_fmt": "∞" if account_limit == 0 else fmt_bytes(account_limit),
            "remaining_bytes": max(0, account_limit - account_used) if account_limit > 0 else 0,
            "expires_at": account_expiry,
            "ip_limit": int(user_origin.get("ip_limit", 0) or 0),
            "speed_limit_bytes": int(user_origin.get("speed_limit_bytes", 0) or 0),
            "custom_uid": str(user_origin.get("custom_uid") or ""),
            "links": links_out,
        }

    # Legacy subscription groups remain supported for existing public URLs.
    async with SUBS_LOCK:
        sub_entry = next(((sid, s) for sid, s in SUBS.items() if s.get("uuid_key") == uuid_key), None)
    if not sub_entry:
        raise HTTPException(status_code=404, detail="not found")
    sub_id, sub = sub_entry

    has_pw = sub.get("password_hash") is not None
    if has_pw:
        pw = request.query_params.get("pw", "")
        if hash_password(pw) != sub["password_hash"]:
            return JSONResponse({"locked": True, "name": sub["name"]})

    host = get_host(request)
    link_ids = sub.get("link_ids", [])
    async with LINKS_LOCK:
        snap = dict(LINKS)

    links_out = []
    active_conns = 0
    for lid in link_ids:
        link = snap.get(lid)
        if not link:
            continue
        allowed = is_link_allowed(link)
        conn_count = sum(1 for c in connections.values() if c.get("uuid") == lid)
        active_conns += conn_count
        proto = link.get("protocol", DEFAULT_PROTOCOL)
        links_out.append({
            "uuid": lid,
            "label": link["label"],
            "active": allowed,
            "protocol": proto,
            "used_bytes": link.get("used_bytes", 0),
            "used_fmt": fmt_bytes(link.get("used_bytes", 0)),
            "limit_bytes": link.get("limit_bytes", 0),
            "limit_fmt": "∞" if link.get("limit_bytes", 0) == 0 else fmt_bytes(link["limit_bytes"]),
            "expires_at": link.get("expires_at"),
            "custom_uid": link.get("custom_uid", ""),
            "client_link": vless_link_for_link(link, lid, host),
            "vless_link": vless_link_for_link(link, lid, host),
            "sub_url": f"{get_public_origin(request)}/sub/{lid}",
            "connections": conn_count,
            "ip_limit": link.get("ip_limit", 0),
            "speed_limit_bytes": link.get("speed_limit_bytes", 0),
        })

    total_used = sum(l["used_bytes"] for l in links_out)
    return {
        "locked": False,
        "shared_user": False,
        "name": sub["name"],
        "desc": sub.get("desc", ""),
        "sub_url": f"{get_public_origin(request)}/sub-group/{uuid_key}",
        "active_connections": active_conns,
        "total_used_fmt": fmt_bytes(total_used),
        "links": links_out,
    }

def _serialize_link_for_admin(link: dict, uid: str, host: str) -> dict:
    """Build one config payload for the admin page."""
    proto = link.get("protocol", DEFAULT_PROTOCOL)
    sub_slug = (link.get("sub_token") or "").strip() or uid
    return {
        "uuid": uid,
        "label": link.get("label", "Config"),
        "note": link.get("note", ""),
        "active": link.get("active", True),
        "expired": is_link_expired(link),
        "allowed": is_link_allowed(link),
        "protocol": proto,
        "trojan_password": link.get("password", "") if split_protocol(proto)[0] == "trojan" else "",
        "used_bytes": link.get("used_bytes", 0),
        "used_fmt": fmt_bytes(link.get("used_bytes", 0)),
        "limit_bytes": link.get("limit_bytes", 0),
        "limit_fmt": "∞" if link.get("limit_bytes", 0) == 0 else fmt_bytes(link["limit_bytes"]),
        "expires_at": link.get("expires_at"),
        "custom_uid": link.get("custom_uid", ""),
        "client_link": vless_link_for_link(link, uid, host),
        "vless_link": vless_link_for_link(link, uid, host),  # backwards-compatible alias
        "sub_url": f"https://{host}/sub/{sub_slug}",
        "sub_token": link.get("sub_token", ""),
        "connections": sum(1 for c in connections.values() if c.get("uuid") == uid),
        "ip_limit": link.get("ip_limit", 0),
        "speed_limit_bytes": link.get("speed_limit_bytes", 0),
        "port": link.get("port", DEFAULT_PORT),
        "fingerprint": link.get("fingerprint", DEFAULT_FINGERPRINT),
    }


@app.get("/api/admin/all")
async def admin_all_data(request: Request, _=Depends(require_auth)):
    """Build the complete configs and subscription groups payload for the admin page."""
    host = get_host(request)
    async with LINKS_LOCK:
        snap_links = dict(LINKS)
    async with SUBS_LOCK:
        snap_subs = dict(SUBS)

    # Grouping
    groups = []
    grouped_uids = set()
    for sid, s in snap_subs.items():
        link_ids = s.get("link_ids", [])
        group_links = []
        for lid in link_ids:
            link = snap_links.get(lid)
            if not link:
                continue
            group_links.append(_serialize_link_for_admin(link, lid, host))
            grouped_uids.add(lid)
        groups.append({
            "sub_id": sid,
            "name": s.get("name", ""),
            "desc": s.get("desc", ""),
            "has_password": s.get("password_hash") is not None,
            "public_url": f"https://{host}/p/{s.get('uuid_key','')}",
            "sub_url": f"https://{host}/sub-group/{s.get('uuid_key','')}",
            "links": group_links,
        })

    # Ungrouped configs
    ungrouped = []
    for uid, link in snap_links.items():
        if uid not in grouped_uids:
            ungrouped.append(_serialize_link_for_admin(link, uid, host))

    # Aggregate stats
    all_links = list(snap_links.values())
    total_used = sum(l.get("used_bytes", 0) for l in all_links)
    active_count = sum(1 for l in all_links if is_link_allowed(l))
    expired_count = sum(1 for l in all_links if is_link_expired(l))
    disabled_count = sum(1 for l in all_links if not l.get("active", True))

    return {
        "total": len(all_links),
        "active": active_count,
        "expired": expired_count,
        "disabled": disabled_count,
        "total_used_bytes": total_used,
        "total_used_fmt": fmt_bytes(total_used),
        "active_connections": len(connections),
        "groups_count": len(snap_subs),
        "groups": groups,
        "ungrouped": ungrouped,
        "sub_all_url": f"https://{host}/sub-all",
    }

@app.get("/api/public/one/{uuid}")
async def public_single_data(uuid: str, request: Request):
    # A User URL may resolve by exact profile UUID, shared Sub Token, or
    # logical User ID. Return account-wide quota plus every selected Inbound.
    async with LINKS_LOCK:
        real_uid, origin = find_link_by_key(uuid)
        if origin:
            user_group_id = str(origin.get("user_group_id") or real_uid)
            user_profiles = [
                (profile_id, dict(profile))
                for profile_id, profile in LINKS.items()
                if str(profile.get("user_group_id") or profile_id) == user_group_id
            ]
        else:
            user_profiles = []

    if origin and user_profiles:
        host = get_host(request)
        public_origin = get_public_origin(request)
        used = logical_user_used_bytes(origin)
        limit = int(origin.get("limit_bytes", 0) or 0)
        remaining = max(0, limit - used) if limit > 0 else 0
        up_bytes = 0
        down_bytes = 0
        connection_count = 0
        last_online_values = []
        profile_views = []

        for profile_id, profile in user_profiles:
            profile_used = max(0, int(profile.get("used_bytes", 0) or 0))
            profile_up = max(0, int(profile.get("up_bytes", 0) or 0))
            profile_down = max(0, int(profile.get("down_bytes", 0) or 0))
            if profile_up + profile_down == 0 and profile_used > 0:
                profile_up = int(profile_used * 0.3)
                profile_down = profile_used - profile_up
            up_bytes += profile_up
            down_bytes += profile_down

            profile_connections = [
                connection for connection in connections.values()
                if str(connection.get("uuid") or "") == profile_id
            ]
            connection_count += len(profile_connections)
            for connection in profile_connections:
                connected_at = connection.get("connected_at")
                if connected_at:
                    last_online_values.append(str(connected_at))
            if profile.get("last_online"):
                last_online_values.append(str(profile["last_online"]))

            inbound_id = str(profile.get("inbound_id") or "")
            inbound = INBOUNDS.get(inbound_id) or {}
            inbound_name = str(
                inbound.get("remark") or inbound.get("name") or inbound_id
                or profile.get("protocol") or "Inbound"
            )
            client_link = vless_link_for_link(profile, profile_id, host)
            profile_views.append({
                "uuid": profile_id,
                "label": inbound_name,
                "inbound_name": inbound_name,
                "inbound_id": inbound_id,
                "protocol": profile.get("protocol", DEFAULT_PROTOCOL),
                "active": is_link_allowed(profile),
                "expired": is_link_expired(profile),
                "used_bytes": profile_used,
                "used_fmt": fmt_bytes(profile_used),
                "connections": len(profile_connections),
                "client_link": client_link,
                "vless_link": client_link,
            })

        profile_views.sort(key=lambda item: (item["label"].casefold(), item["uuid"]))
        first_profile_id, first_profile = user_profiles[0]
        first_client_link = vless_link_for_link(first_profile, first_profile_id, host)
        token = (str(origin.get("sub_token") or "").strip()
                 or str(origin.get("user_group_id") or real_uid))
        expiry = origin.get("expires_at")
        expired = is_link_expired(origin)
        active = any(item["active"] for item in profile_views)
        last_online = max(last_online_values) if last_online_values else None

        return {
            "shared_user": True,
            "uuid": str(origin.get("user_group_id") or real_uid),
            "label": str(origin.get("label") or origin.get("email") or "User"),
            "note": str(origin.get("note") or ""),
            "active": active,
            "expired": expired,
            "protocol": profile_views[0]["protocol"] if len(profile_views) == 1 else "multi",
            "used_bytes": used,
            "used_fmt": fmt_bytes(used),
            "limit_bytes": limit,
            "limit_fmt": "∞" if limit == 0 else fmt_bytes(limit),
            "remaining_bytes": remaining,
            "remaining_fmt": "∞" if limit == 0 else fmt_bytes(remaining),
            "up_bytes": up_bytes,
            "up_fmt": fmt_bytes(up_bytes),
            "down_bytes": down_bytes,
            "down_fmt": fmt_bytes(down_bytes),
            "expires_at": expiry,
            "last_online": last_online,
            "custom_uid": origin.get("custom_uid", ""),
            "client_link": first_client_link,
            "vless_link": first_client_link,
            "sub_url": f"{public_origin}/sub/{token}",
            "connections": connection_count,
            "ip_limit": int(origin.get("ip_limit", 0) or 0),
            "speed_limit_bytes": int(origin.get("speed_limit_bytes", 0) or 0),
            "profiles": profile_views,
            "profile_count": len(profile_views),
        }

    # Legacy single-profile URLs remain supported.
    async with LINKS_LOCK:
        link = LINKS.get(uuid)
    if not link:
        raise HTTPException(status_code=404, detail="not found")
    host = get_host(request)
    allowed = is_link_allowed(link)
    conn_count = sum(1 for c in connections.values() if c.get("uuid") == uuid)

    last_online = None
    for connection in connections.values():
        if connection.get("uuid") == uuid:
            connected_at = connection.get("connected_at")
            if connected_at and (last_online is None or connected_at > last_online):
                last_online = connected_at
    if last_online is None:
        last_online = link.get("last_online")

    used = int(link.get("used_bytes", 0) or 0)
    up_bytes = int(link.get("up_bytes", 0) or 0)
    down_bytes = int(link.get("down_bytes", 0) or 0)
    if up_bytes + down_bytes == 0 and used > 0:
        up_bytes = int(used * 0.3)
        down_bytes = used - up_bytes
    limit = int(link.get("limit_bytes", 0) or 0)
    remaining = max(0, limit - used) if limit > 0 else 0
    proto = link.get("protocol", DEFAULT_PROTOCOL)
    sub_slug = (link.get("sub_token") or "").strip() or uuid
    client_link = vless_link_for_link(link, uuid, host)

    return {
        "uuid": uuid,
        "label": link.get("label", "Config"),
        "note": link.get("note", ""),
        "active": allowed,
        "expired": is_link_expired(link),
        "protocol": proto,
        "used_bytes": used,
        "used_fmt": fmt_bytes(used),
        "limit_bytes": limit,
        "limit_fmt": "∞" if limit == 0 else fmt_bytes(limit),
        "remaining_bytes": remaining,
        "remaining_fmt": "∞" if limit == 0 else fmt_bytes(remaining),
        "up_bytes": up_bytes,
        "up_fmt": fmt_bytes(up_bytes),
        "down_bytes": down_bytes,
        "down_fmt": fmt_bytes(down_bytes),
        "expires_at": link.get("expires_at"),
        "last_online": last_online,
        "custom_uid": link.get("custom_uid", ""),
        "client_link": client_link,
        "vless_link": client_link,
        "sub_url": f"{get_public_origin(request)}/sub/{sub_slug}",
        "connections": conn_count,
        "ip_limit": link.get("ip_limit", 0),
        "speed_limit_bytes": link.get("speed_limit_bytes", 0),
        "profiles": [{
            "uuid": uuid,
            "label": link.get("label", "Config"),
            "protocol": proto,
            "active": allowed,
            "expired": is_link_expired(link),
            "used_bytes": used,
            "connections": conn_count,
            "client_link": client_link,
            "vless_link": client_link,
        }],
        "profile_count": 1,
    }

# ═══════════════════════════════════════════════════════════════════════════
#  SERVER INFO — IP + Location (cached)
# ═══════════════════════════════════════════════════════════════════════════
_server_info_cache: dict | None = None
_server_info_lock = asyncio.Lock()

_COUNTRY_FA = {
    "IR": "ایران", "US": "آمریکا", "DE": "آلمان", "NL": "هلند", "FR": "فرانسه",
    "GB": "انگلستان", "TR": "ترکیه", "AE": "امارات", "CA": "کانادا",
    "IN": "هند", "SG": "سنگاپور", "JP": "ژاپن", "CN": "چین", "RU": "روسیه",
    "IT": "ایتالیا", "ES": "اسپانیا", "SE": "سوئد", "FI": "فینلاند",
    "NO": "نروژ", "DK": "دانمارک", "PL": "پلند", "AT": "اتریش",
    "CH": "سوئیس", "BE": "بلژیک", "IE": "ایرلند", "PT": "پرتغال",
    "RO": "رومانی", "BG": "بلغارستان", "HU": "مجارستان", "CZ": "چک",
    "GR": "یونان", "UA": "اوکراین", "KR": "کره جنوبی", "AU": "استرالیا",
    "BR": "برزیل", "MX": "مکزیک", "AR": "آرژانتین", "ZA": "آفریقای جنوبی",
    "EG": "مصر", "SA": "عربستان", "QA": "قطر", "KW": "کویت",
    "BH": "بحرین", "OM": "عمان", "JO": "اردن", "LB": "لبنان",
    "IQ": "عراق", "PK": "پاکستان", "AF": "افغانستان", "AZ": "آذربایجان",
    "AM": "ارمنستان", "GE": "گرجستان", "TM": "ترکمنستان", "UZ": "ازبکستان",
    "KZ": "قزاقستان", "KG": "قرقیزستان", "TJ": "تاجیکستان",
}

def _cc_to_flag(cc: str) -> str:
    """Convert a country code to its flag emoji."""
    cc = (cc or "").upper()
    if len(cc) != 2 or not cc.isalpha():
        return "🌐"
    try:
        return chr(0x1F1E6 + ord(cc[0]) - 65) + chr(0x1F1E6 + ord(cc[1]) - 65)
    except Exception:
        return "🌐"

def _cc_to_fa(cc: str) -> str:
    return _COUNTRY_FA.get((cc or "").upper(), "")

@app.get("/api/server-info")
async def api_server_info(_=Depends(require_auth)):
    """Fetch and cache server IP and geolocation information once."""
    global _server_info_cache
    if _server_info_cache is not None:
        return _server_info_cache
    async with _server_info_lock:
        if _server_info_cache is not None:
            return _server_info_cache
        try:
            r = await http_client.get(
                "http://ip-api.com/json/?fields=status,country,countryCode,regionName,city,isp,org,as,query,timezone",
                timeout=10,
            )
            data = r.json()
            if data.get("status") == "success":
                cc = data.get("countryCode", "")
                _server_info_cache = {
                    "ip": data.get("query", ""),
                    "country": data.get("country", ""),
                    "country_fa": _cc_to_fa(cc),
                    "country_code": (cc or "").lower(),
                    "flag": _cc_to_flag(cc),
                    "region": data.get("regionName", ""),
                    "city": data.get("city", ""),
                    "isp": data.get("isp", ""),
                    "org": data.get("org", ""),
                    "asn": data.get("as", ""),
                    "timezone": data.get("timezone", ""),
                }
                logger.info(f"Server info cached: {_server_info_cache['ip']} ({_server_info_cache['country']})")
            else:
                _server_info_cache = {"error": "unavailable"}
        except Exception as e:
            logger.warning(f"server-info fetch failed: {e}")
            _server_info_cache = {"error": "unavailable"}
    return _server_info_cache

# ── HTML pages (login + dashboard) ─────────────────────────────────────────
from pages import LOGIN_HTML, DASHBOARD_HTML

@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return RedirectResponse(url="/")

@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request):
    if not await is_valid_session(request.cookies.get(SESSION_COOKIE)):
        return RedirectResponse(url="/")
    await ensure_default_link()
    return HTMLResponse(content=DASHBOARD_HTML)

@app.get("/test-ws", response_class=HTMLResponse)
async def test_ws_redirect():
    return HTMLResponse(content="<script>location.href='/dashboard'</script>")

if __name__ == "__main__":
    uvicorn.run(
        "main:app", host="0.0.0.0", port=CONFIG["port"], log_level="info", workers=1,
        ws_ping_interval=20.0,    # server→client WS ping keeps idle tunnels alive through the edge proxy
        ws_ping_timeout=60.0,     # tolerate short event-loop stalls / slow mobile links (default 20s kills the tunnel)
        timeout_keep_alive=75,    # default 5s races with the proxy reusing idle upstream connections (XHTTP POSTs)
    )
