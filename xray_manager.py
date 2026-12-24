"""Lifecycle and dynamic-user manager for the private Xray Core instance."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger("OMIDIRAN_PANEL.xray")


class XrayManager:
    """Own one local Xray process and reconcile its VLESS WS users with panel state."""

    INBOUND_TAG = "omid-vless-ws"

    def __init__(self) -> None:
        self.binary = os.environ.get("XRAY_BINARY", "/usr/local/bin/xray")
        self.api_addr = os.environ.get("XRAY_API_ADDR", "127.0.0.1:10085")
        self.api_host, port_text = self.api_addr.rsplit(":", 1)
        self.api_port = int(port_text)
        self.listen_host = os.environ.get("XRAY_LISTEN_HOST", "127.0.0.1")
        self.listen_port = int(os.environ.get("XRAY_LISTEN_PORT", "10001"))
        self.ws_path = os.environ.get("XRAY_WS_PATH", "/vless")
        self.work_dir = Path(os.environ.get("XRAY_WORK_DIR", "/tmp/omid-xray"))
        self.config_path = self.work_dir / "config.json"
        self.process: asyncio.subprocess.Process | None = None
        self._log_task: asyncio.Task | None = None
        self._sync_task: asyncio.Task | None = None
        self._lock = asyncio.Lock()
        self._managed: dict[str, str] = {}

    @property
    def running(self) -> bool:
        return self.process is not None and self.process.returncode is None

    @staticmethod
    def _email(uid: str) -> str:
        return "omid-" + str(uid).strip().lower()

    @staticmethod
    def _eligible(uid: str, link: dict[str, Any] | None) -> bool:
        if not link or str(link.get("protocol") or "") != "vless-ws":
            return False
        if not bool(link.get("active", True)):
            return False
        limit = int(link.get("limit_bytes", 0) or 0)
        used = int(link.get("used_bytes", 0) or 0)
        if limit > 0 and used >= limit:
            return False
        expires_at = link.get("expires_at")
        if expires_at:
            try:
                expiry = datetime.fromisoformat(str(expires_at))
                now = datetime.now(expiry.tzinfo) if expiry.tzinfo else datetime.now()
                if now >= expiry:
                    return False
            except (TypeError, ValueError):
                # An invalid expiry must not grant a user an indefinite account.
                return False
        return True

    def _inbound(self, users: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "tag": self.INBOUND_TAG,
            "listen": self.listen_host,
            "port": self.listen_port,
            "protocol": "vless",
            "settings": {"users": users, "decryption": "none"},
            "streamSettings": {
                "method": "websocket",
                "security": "none",
                "wsSettings": {"path": self.ws_path},
            },
        }

    def _base_config(self, links: dict[str, dict[str, Any]]) -> dict[str, Any]:
        users = [
            {"id": uid, "email": self._email(uid), "level": 0}
            for uid, link in links.items()
            if self._eligible(uid, link)
        ]
        return {
            "log": {"loglevel": os.environ.get("XRAY_LOG_LEVEL", "warning")},
            "api": {
                "tag": "api",
                "listen": self.api_addr,
                "services": ["HandlerService", "StatsService"],
            },
            "stats": {},
            "policy": {
                "levels": {
                    "0": {
                        "statsUserUplink": True,
                        "statsUserDownlink": True,
                    }
                }
            },
            "inbounds": [self._inbound(users)],
            "outbounds": [{"tag": "direct", "protocol": "freedom"}],
            # Route VLESS data explicitly to freedom; the API module also
            # creates its own tagged outbound and must not become the default.
            "routing": {
                "rules": [
                    {
                        "type": "field",
                        "inboundTag": [self.INBOUND_TAG],
                        "outboundTag": "direct",
                    }
                ]
            },
        }

    async def _read_logs(self) -> None:
        process = self.process
        if process is None or process.stdout is None:
            return
        while True:
            line = await process.stdout.readline()
            if not line:
                return
            message = line.decode("utf-8", errors="replace").rstrip()
            if message:
                logger.info("[xray] %s", message[:1200])

    async def _wait_for_api(self, timeout: float = 25.0) -> None:
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout
        last_error: Exception | None = None
        while loop.time() < deadline:
            if not self.running:
                raise RuntimeError("Xray exited before its API listener became ready")
            try:
                reader, writer = await asyncio.open_connection(self.api_host, self.api_port)
                writer.close()
                await writer.wait_closed()
                return
            except OSError as exc:
                last_error = exc
                await asyncio.sleep(0.25)
        raise RuntimeError(f"Xray API did not become ready at {self.api_addr}: {last_error}")

    async def _run_cli(self, *args: str, timeout: float = 15.0) -> str:
        if not self.running:
            raise RuntimeError("Xray Core is not running")
        proc = await asyncio.create_subprocess_exec(
            self.binary,
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        try:
            output, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            raise RuntimeError(f"Xray CLI timed out: {' '.join(args[:2])}")
        message = (output or b"").decode("utf-8", errors="replace").strip()
        if proc.returncode != 0:
            raise RuntimeError(
                f"Xray CLI failed ({proc.returncode}) for {' '.join(args[:2])}: {message[-1000:]}"
            )
        return message

    async def _add_user(self, uid: str) -> None:
        email = self._email(uid)
        user_config = {
            "inbounds": [
                {
                    **self._inbound([]),
                    # Xray's CLI API adu parser currently accepts the legacy
                    # clients field; the running core config uses documented users.
                    "settings": {
                        "clients": [{"id": uid, "email": email, "level": 0}],
                        "decryption": "none",
                    },
                }
            ]
        }
        self.work_dir.mkdir(parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(prefix="add-user-", suffix=".json", dir=self.work_dir)
        os.close(fd)
        path = Path(name)
        try:
            path.write_text(json.dumps(user_config), encoding="utf-8")
            output = await self._run_cli(
                "api", "adu", f"--server={self.api_addr}", str(path)
            )
            logger.info("Xray user added: %s %s", email, output[-200:])
            self._managed[uid] = email
        finally:
            path.unlink(missing_ok=True)

    async def _remove_user(self, uid: str) -> None:
        email = self._managed.get(uid) or self._email(uid)
        output = await self._run_cli(
            "api", "rmu", f"--server={self.api_addr}",
            f"-tag={self.INBOUND_TAG}", email,
        )
        logger.info("Xray user removed: %s %s", email, output[-200:])
        self._managed.pop(uid, None)

    async def start(self, links: dict[str, dict[str, Any]]) -> None:
        self.work_dir.mkdir(parents=True, exist_ok=True)
        snapshot = {uid: dict(link) for uid, link in links.items()}
        config = self._base_config(snapshot)
        self.config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")

        test = await asyncio.create_subprocess_exec(
            self.binary, "run", "-test", "-config", str(self.config_path),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        test_output, _ = await test.communicate()
        if test.returncode != 0:
            detail = (test_output or b"").decode("utf-8", errors="replace")
            raise RuntimeError(f"Xray config validation failed: {detail[-2000:]}")

        self.process = await asyncio.create_subprocess_exec(
            self.binary, "run", "-config", str(self.config_path),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        self._log_task = asyncio.create_task(self._read_logs(), name="omid-xray-logs")
        await self._wait_for_api()

        self._managed = {
            uid: self._email(uid)
            for uid, link in snapshot.items()
            if self._eligible(uid, link)
        }
        logger.info(
            "Xray Core started: version-pinned local inbound=%s:%s active_vless_users=%s",
            self.listen_host, self.listen_port, len(self._managed),
        )
        self._sync_task = asyncio.create_task(
            self._sync_loop(links), name="omid-xray-user-sync"
        )

    async def sync_user(self, uid: str, link: dict[str, Any] | None) -> None:
        if not self.running:
            return
        async with self._lock:
            desired = self._eligible(uid, link)
            present = uid in self._managed
            if desired and not present:
                await self._add_user(uid)
            elif present and not desired:
                await self._remove_user(uid)

    async def sync_all(self, links: dict[str, dict[str, Any]]) -> None:
        if not self.running:
            return
        # The panel mutates LINKS under this same lock. Snapshot it atomically so
        # periodic reconciliation cannot die with "dictionary changed size".
        from main import LINKS_LOCK

        async with LINKS_LOCK:
            snapshot = {uid: dict(link) for uid, link in links.items()}
        desired = {
            uid for uid, link in snapshot.items()
            if self._eligible(uid, link)
        }
        async with self._lock:
            for uid in sorted(set(self._managed) - desired):
                try:
                    await self._remove_user(uid)
                except Exception:
                    logger.exception("Could not remove disabled/expired Xray user %s", uid[:8])
            for uid in sorted(desired - set(self._managed)):
                try:
                    await self._add_user(uid)
                except Exception:
                    logger.exception("Could not add active Xray user %s", uid[:8])

    async def _sync_loop(self, links: dict[str, dict[str, Any]]) -> None:
        while True:
            await asyncio.sleep(5)
            if not self.running:
                logger.error("Xray Core process is no longer running")
                return
            await self.sync_all(links)

    async def stop(self) -> None:
        if self._sync_task:
            self._sync_task.cancel()
            try:
                await self._sync_task
            except asyncio.CancelledError:
                pass
            self._sync_task = None

        process = self.process
        if process and process.returncode is None:
            process.terminate()
            try:
                await asyncio.wait_for(process.wait(), timeout=8)
            except asyncio.TimeoutError:
                process.kill()
                await process.wait()
        self.process = None

        if self._log_task:
            try:
                await asyncio.wait_for(self._log_task, timeout=1)
            except (asyncio.TimeoutError, asyncio.CancelledError):
                self._log_task.cancel()
            self._log_task = None

        logger.info("Xray Core stopped")
