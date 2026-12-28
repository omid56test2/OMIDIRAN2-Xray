"""Multi-inbound Xray Core lifecycle and dynamic user reconciliation.

Only WebSocket profiles are currently managed by Xray. XHTTP remains on the
existing adapter until it has an end-to-end native Xray + public ingress path.
All Xray sockets bind to loopback; the FastAPI ingress remains the public edge.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

from inbound_registry import legacy_inbound_id, normalize_protocol, protocol_parts

logger = logging.getLogger("OMIDIRAN_PANEL.xray")
_SUPPORTED_FAMILIES = {"vless", "vmess", "trojan", "shadowsocks"}


class XrayManager:
    """Own one Xray process with one private listener per active WS Inbound."""

    def __init__(self) -> None:
        self.binary = os.environ.get("XRAY_BINARY", "/usr/local/bin/xray")
        self.api_addr = os.environ.get("XRAY_API_ADDR", "127.0.0.1:10085")
        self.api_host, port_text = self.api_addr.rsplit(":", 1)
        self.api_port = int(port_text)
        self.listen_host = os.environ.get("XRAY_LISTEN_HOST", "127.0.0.1")
        self.listen_port = int(os.environ.get("XRAY_LISTEN_PORT", "10001"))
        self.work_dir = Path(os.environ.get("XRAY_WORK_DIR", "/tmp/omid-xray"))
        self.config_path = self.work_dir / "config.json"
        self.process: asyncio.subprocess.Process | None = None
        self._log_task: asyncio.Task | None = None
        self._sync_task: asyncio.Task | None = None
        self._lock = asyncio.Lock()
        self._managed: dict[str, tuple[str, str, str]] = {}
        self._inbounds: dict[str, dict[str, Any]] = {}
        self._targets: dict[str, dict[str, Any]] = {}
        self._links_ref: dict[str, dict[str, Any]] | None = None
        self._inbounds_ref: dict[str, dict[str, Any]] | None = None

    @property
    def running(self) -> bool:
        return self.process is not None and self.process.returncode is None

    @staticmethod
    def _email(uid: str) -> str:
        return "omid-" + str(uid).strip().lower()

    @staticmethod
    def _link_inbound_id(uid: str, link: dict[str, Any]) -> str:
        return str(link.get("inbound_id") or legacy_inbound_id(
            link.get("protocol"), link.get("port", 443)
        ))

    @staticmethod
    def _tag(inbound_id: str) -> str:
        return "omid-in-" + hashlib.sha256(str(inbound_id).encode("utf-8")).hexdigest()[:16]

    @staticmethod
    def _path(inbound_id: str) -> str:
        return "/omid/" + hashlib.sha256(str(inbound_id).encode("utf-8")).hexdigest()[:20]

    @staticmethod
    def _is_runtime_inbound(inbound: dict[str, Any] | None) -> bool:
        if not inbound or not bool(inbound.get("enabled", True)):
            return False
        family, transport, _mode = protocol_parts(inbound.get("protocol"))
        if family not in _SUPPORTED_FAMILIES or transport != "ws":
            return False
        runtime_mode = str(inbound.get("runtime_mode") or "")
        return runtime_mode in ("", "xray-core") and inbound.get("transport", "ws") == "ws"

    @staticmethod
    def _eligible(
        uid: str,
        link: dict[str, Any] | None,
        inbounds: dict[str, dict[str, Any]] | None = None,
    ) -> bool:
        if not link:
            return False
        family, transport, _mode = protocol_parts(link.get("protocol"))
        if family not in _SUPPORTED_FAMILIES or transport != "ws":
            return False
        if inbounds is not None:
            inbound_id = XrayManager._link_inbound_id(uid, link)
            inbound = inbounds.get(inbound_id)
            if not XrayManager._is_runtime_inbound(inbound):
                return False
            if normalize_protocol(link.get("protocol")) != normalize_protocol(inbound.get("protocol")):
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
                return False
        return True

    def _new_target(
        self,
        inbound_id: str,
        inbound: dict[str, Any],
        reserved_ports: set[int] | None = None,
    ) -> dict[str, Any]:
        """Allocate one deterministic loopback listener without moving live listeners."""
        digest = hashlib.sha256(str(inbound_id).encode("utf-8")).digest()
        used_ports = set(reserved_ports or ())
        used_ports.update(
            int(target["port"]) for target in self._targets.values()
            if target.get("port") is not None
        )
        if normalize_protocol(inbound.get("protocol")) == "vless-ws" and inbound.get("source") == "legacy-migration":
            candidate = self.listen_port
        else:
            candidate = 12000 + (int.from_bytes(digest[:2], "big") % 30000)
        start = candidate
        while candidate in used_ports or candidate == self.api_port:
            candidate += 1
            if candidate > 62000:
                candidate = 12000
            if candidate == start:
                raise RuntimeError("No free private Xray listener ports are available.")
        legacy_vless = (
            normalize_protocol(inbound.get("protocol")) == "vless-ws"
            and inbound.get("source") == "legacy-migration"
        )
        if not legacy_vless and candidate == self.listen_port:
            candidate += 1
            while candidate in used_ports or candidate == self.api_port:
                candidate += 1
        return {
            "tag": "omid-vless-ws" if legacy_vless else self._tag(inbound_id),
            "host": self.listen_host,
            "port": candidate,
            "path": "/vless" if legacy_vless else self._path(inbound_id),
            "protocol": normalize_protocol(inbound.get("protocol")),
            "family": protocol_parts(inbound.get("protocol"))[0],
        }

    def _allocate_targets(
        self,
        inbounds: dict[str, dict[str, Any]],
    ) -> dict[str, dict[str, Any]]:
        # Startup builds a fresh complete table. Runtime additions use
        # _new_target() directly and never recalculate live listener ports.
        self._targets = {}
        targets: dict[str, dict[str, Any]] = {}
        used_ports: set[int] = set()
        for inbound_id, inbound in sorted(inbounds.items()):
            if not self._is_runtime_inbound(inbound):
                continue
            target = self._new_target(inbound_id, inbound, used_ports)
            targets[inbound_id] = target
            used_ports.add(int(target["port"]))
        return targets

    @staticmethod
    def _email_for_user(uid: str, link: dict[str, Any]) -> str:
        # Keep the same StatsService identity in startup config, HandlerService
        # add/remove, and reconciliation. The shared UID intentionally groups
        # the logical user's profiles across their different Inbound tags.
        return XrayManager._email(uid)

    @staticmethod
    def _xray_user(uid: str, link: dict[str, Any], family: str) -> dict[str, Any]:
        email = XrayManager._email_for_user(uid, link)
        # VMess requires a canonical UUID. Keep its immutable profile UUID;
        # the editable Client ID applies to VLESS, not VMess.
        client_uuid = str(uid).strip() if family == "vmess" else str(link.get("client_uuid") or uid).strip()
        if family == "trojan":
            return {
                "password": str(link.get("password") or client_uuid),
                "email": email,
                "level": 0,
            }
        if family == "vmess":
            return {"id": client_uuid, "email": email, "level": 0}
        if family == "shadowsocks":
            return {
                "password": str(link.get("ss_password") or (client_uuid if link.get("client_uuid") else "")),
                "method": str(link.get("ss_method") or "aes-256-gcm"),
                "email": email,
                "level": 0,
            }
        return {"id": client_uuid, "email": email, "level": 0}

    @staticmethod
    def _credential_signature(uid: str, link: dict[str, Any], family: str) -> str:
        """Fingerprint the live Xray credential so edits trigger replacement."""
        return json.dumps(
            XrayManager._xray_user(uid, link, family),
            sort_keys=True,
            separators=(",", ":"),
        )

    def _build_inbound(
        self,
        inbound_id: str,
        inbound: dict[str, Any],
        target: dict[str, Any],
        links: dict[str, dict[str, Any]],
    ) -> dict[str, Any]:
        family = target["family"]
        users = [
            self._xray_user(uid, link, family)
            for uid, link in links.items()
            if self._link_inbound_id(uid, link) == inbound_id
            and self._eligible(uid, link, {inbound_id: inbound})
        ]
        settings: dict[str, Any] = {"users": users}
        if family == "vless":
            settings["decryption"] = "none"
        elif family == "shadowsocks":
            settings.update({
                "network": "tcp",
                "method": str(inbound.get("ss_method") or "aes-256-gcm"),
                "password": str(inbound.get("ss_master_password") or "internal-placeholder"),
            })
        return {
            "tag": target["tag"],
            "listen": target["host"],
            "port": target["port"],
            "protocol": family,
            "settings": settings,
            "streamSettings": {
                "method": "websocket",
                "security": "none",
                "wsSettings": {"path": target["path"]},
            },
        }

    def _base_config(
        self,
        links: dict[str, dict[str, Any]],
        inbounds: dict[str, dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        # Preserve the unit-test / local-dev call shape and the original private
        # VLESS listener when no registry was supplied.
        if inbounds is None:
            default_id = legacy_inbound_id("vless-ws", 443)
            inbounds = {
                default_id: {
                    "id": default_id,
                    "protocol": "vless-ws",
                    "family": "vless",
                    "transport": "ws",
                    "port": 443,
                    "enabled": True,
                    "source": "legacy-migration",
                    "runtime_mode": "xray-core",
                }
            }
        self._targets = self._allocate_targets(inbounds)
        config_inbounds = [
            self._build_inbound(inbound_id, inbound, self._targets[inbound_id], links)
            for inbound_id, inbound in sorted(inbounds.items())
            if inbound_id in self._targets
        ]
        tags = [item["tag"] for item in config_inbounds]
        rules = [
            {"type": "field", "inboundTag": [tag], "outboundTag": "direct"}
            for tag in tags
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
            "inbounds": config_inbounds,
            "outbounds": [{"tag": "direct", "protocol": "freedom"}],
            "routing": {"rules": rules},
        }

    def get_ws_url(self, inbound_id: str | None) -> str:
        target = self._targets.get(str(inbound_id or ""))
        if target is None:
            raise RuntimeError("The selected Inbound has no active Xray WebSocket listener.")
        return f"ws://{target['host']}:{target['port']}{target['path']}"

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
                _reader, writer = await asyncio.open_connection(self.api_host, self.api_port)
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

    def _inbound_payload(self, inbound_id: str, inbound: dict[str, Any], target: dict[str, Any]) -> dict[str, Any]:
        family = target["family"]
        settings: dict[str, Any] = {"users": []}
        if family == "vless":
            settings["decryption"] = "none"
        elif family == "shadowsocks":
            settings.update({
                "network": "tcp",
                "method": str(inbound.get("ss_method") or "aes-256-gcm"),
                "password": str(inbound.get("ss_master_password") or "internal-placeholder"),
            })
        return {
            "inbounds": [{
                "tag": target["tag"],
                "listen": target["host"],
                "port": target["port"],
                "protocol": family,
                "settings": settings,
                "streamSettings": {
                    "method": "websocket",
                    "security": "none",
                    "wsSettings": {"path": target["path"]},
                },
            }]
        }

    async def _write_temp_json(self, prefix: str, payload: dict[str, Any]) -> Path:
        self.work_dir.mkdir(parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(prefix=prefix, suffix=".json", dir=self.work_dir)
        os.close(fd)
        path = Path(name)
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        return path

    async def _add_inbound(self, inbound_id: str, inbound: dict[str, Any]) -> None:
        target = self._targets.get(inbound_id)
        if target is None:
            raise RuntimeError("No private listener was allocated for this Inbound.")
        path = await self._write_temp_json(
            "add-inbound-",
            self._inbound_payload(inbound_id, inbound, target),
        )
        try:
            output = await self._run_cli(
                "api", "adi", f"--server={self.api_addr}", str(path)
            )
            logger.info("Xray Inbound added: %s (%s)", target["tag"], output[-160:])
            self._inbounds[inbound_id] = dict(inbound)
        finally:
            path.unlink(missing_ok=True)

    async def _remove_inbound(self, inbound_id: str) -> None:
        target = self._targets.get(inbound_id)
        if target is None:
            self._inbounds.pop(inbound_id, None)
            return
        # All managed users are removed together with the handler. API removals
        # are idempotent from this manager's perspective.
        output = await self._run_cli(
            "api", "rmi", f"--server={self.api_addr}", target["tag"]
        )
        logger.info("Xray Inbound removed: %s %s", target["tag"], output[-160:])
        self._managed = {
            uid: managed for uid, managed in self._managed.items()
            if managed[0] != inbound_id
        }
        self._inbounds.pop(inbound_id, None)
        self._targets.pop(inbound_id, None)

    async def _add_user(self, uid: str, link: dict[str, Any], inbound_id: str) -> None:
        inbound = self._inbounds.get(inbound_id)
        target = self._targets.get(inbound_id)
        if inbound is None or target is None:
            raise RuntimeError("Cannot add a user before its Xray Inbound is active.")
        family = target["family"]
        email = self._email_for_user(uid, link)
        user = self._xray_user(uid, link, family)
        # Xray's "api adu" CLI decodes a complete InboundDetourConfig and
        # calls Build() before extracting the clients array; listen and port
        # are required even though HandlerService only consumes tag + user.
        inbound_config = self._inbound_payload(inbound_id, inbound, target)["inbounds"][0]
        if family == "shadowsocks":
            # Xray's adu command extracts ServerConfig.Users for Shadowsocks.
            # Classic AEAD permits per-user method/password and live AddUser.
            inbound_config["settings"] = {
                "network": "tcp",
                "method": str(inbound.get("ss_method") or "aes-256-gcm"),
                "password": str(inbound.get("ss_master_password") or "internal-placeholder"),
                "users": [user],
            }
        else:
            inbound_config["settings"] = {
                "clients": [user],
                **({"decryption": "none"} if family == "vless" else {}),
            }
        user_config = {"inbounds": [inbound_config]}
        path = await self._write_temp_json("add-user-", user_config)
        try:
            output = await self._run_cli(
                "api", "adu", f"--server={self.api_addr}", str(path)
            )
            logger.info("Xray user added: %s to %s %s", email, target["tag"], output[-120:])
            self._managed[uid] = (inbound_id, email, self._credential_signature(uid, link, family))
        finally:
            path.unlink(missing_ok=True)

    async def _remove_user(self, uid: str) -> None:
        managed = self._managed.get(uid)
        if managed is None:
            return
        inbound_id, email = managed[0], managed[1]
        target = self._targets.get(inbound_id)
        if target is None:
            self._managed.pop(uid, None)
            return
        output = await self._run_cli(
            "api", "rmu", f"--server={self.api_addr}",
            f"-tag={target['tag']}", email,
        )
        logger.info("Xray user removed: %s from %s %s", email, target["tag"], output[-120:])
        self._managed.pop(uid, None)

    async def _snapshot(self, links, inbounds):
        try:
            from main import LINKS_LOCK, INBOUNDS_LOCK
            async with LINKS_LOCK:
                link_snapshot = {uid: dict(link) for uid, link in links.items()}
            async with INBOUNDS_LOCK:
                inbound_snapshot = {iid: dict(item) for iid, item in inbounds.items()}
            return link_snapshot, inbound_snapshot
        except Exception:
            return ({uid: dict(link) for uid, link in links.items()},
                    {iid: dict(item) for iid, item in inbounds.items()})

    async def start(
        self,
        links: dict[str, dict[str, Any]],
        inbounds: dict[str, dict[str, Any]] | None = None,
    ) -> None:
        self.work_dir.mkdir(parents=True, exist_ok=True)
        self._links_ref = links
        self._inbounds_ref = inbounds if inbounds is not None else {}
        snapshot, inbound_snapshot = await self._snapshot(links, self._inbounds_ref)
        config = self._base_config(snapshot, inbound_snapshot)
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

        self._inbounds = {
            iid: dict(item) for iid, item in inbound_snapshot.items()
            if iid in self._targets and self._is_runtime_inbound(item)
        }
        self._managed = {
            uid: (
                self._link_inbound_id(uid, link),
                self._email_for_user(uid, link),
                self._credential_signature(uid, link, protocol_parts(link.get("protocol"))[0]),
            )
            for uid, link in snapshot.items()
            if self._eligible(uid, link, inbound_snapshot)
        }
        logger.info(
            "Xray Core started: private_ws_inbounds=%s active_ws_users=%s",
            len(self._inbounds), len(self._managed),
        )
        self._sync_task = asyncio.create_task(
            self._sync_loop(links, self._inbounds_ref),
            name="omid-xray-reconcile",
        )

    async def sync_inbound(self, inbound_id: str, inbound: dict[str, Any] | None) -> None:
        if not self.running:
            return
        async with self._lock:
            exists = inbound_id in self._inbounds
            desired = self._is_runtime_inbound(inbound)
            if inbound is None:
                if exists:
                    await self._remove_inbound(inbound_id)
                return
            if desired and not exists:
                # Allocate a stable private listener without disturbing current
                # sessions, then register it through Xray HandlerService.
                self._targets[inbound_id] = self._new_target(inbound_id, inbound)
                await self._add_inbound(inbound_id, inbound)
            elif exists and not desired:
                await self._remove_inbound(inbound_id)
            elif desired and exists:
                self._inbounds[inbound_id] = dict(inbound)

            if self._links_ref is not None and self._inbounds_ref is not None:
                await self._sync_users_locked(self._links_ref, self._inbounds_ref)

    async def sync_user(self, uid: str, link: dict[str, Any] | None) -> None:
        if not self.running:
            return
        async with self._lock:
            managed = self._managed.get(uid)
            desired_inbound_id = str((link or {}).get("inbound_id") or "")
            desired = bool(
                link
                and self._eligible(uid, link, self._inbounds)
                and desired_inbound_id in self._inbounds
            )
            desired_signature = (
                self._credential_signature(uid, link or {}, protocol_parts((link or {}).get("protocol"))[0])
                if desired else None
            )
            if managed and (
                not desired
                or managed[0] != desired_inbound_id
                or managed[2] != desired_signature
            ):
                await self._remove_user(uid)
            if desired and uid not in self._managed:
                await self._add_user(uid, link or {}, desired_inbound_id)

    async def _sync_users_locked(self, links: dict[str, dict[str, Any]], inbounds: dict[str, dict[str, Any]]) -> None:
        snapshot, inbound_snapshot = await self._snapshot(links, inbounds)
        # Reconcile handlers first so users always have a real listener.
        desired_inbounds = {
            iid: item for iid, item in inbound_snapshot.items()
            if self._is_runtime_inbound(item)
        }
        for iid in sorted(set(self._inbounds) - set(desired_inbounds)):
            try:
                await self._remove_inbound(iid)
            except Exception:
                logger.exception("Could not remove Xray Inbound %s", iid[:12])
        for iid in sorted(set(desired_inbounds) - set(self._inbounds)):
            try:
                self._targets[iid] = self._new_target(iid, desired_inbounds[iid])
                await self._add_inbound(iid, desired_inbounds[iid])
            except Exception:
                logger.exception("Could not add Xray Inbound %s", iid[:12])

        desired_users = {
            uid: (self._link_inbound_id(uid, link), link)
            for uid, link in snapshot.items()
            if self._eligible(uid, link, inbound_snapshot)
            and self._link_inbound_id(uid, link) in self._inbounds
        }
        for uid in sorted(set(self._managed) - set(desired_users)):
            try:
                await self._remove_user(uid)
            except Exception:
                logger.exception("Could not remove disabled/expired Xray user %s", uid[:8])
        for uid in sorted(desired_users):
            inbound_id, link = desired_users[uid]
            managed = self._managed.get(uid)
            if managed and managed[0] != inbound_id:
                try:
                    await self._remove_user(uid)
                except Exception:
                    logger.exception("Could not move Xray user %s between Inbounds", uid[:8])
                    continue
                managed = None
            family = protocol_parts(link.get("protocol"))[0]
            desired_signature = self._credential_signature(uid, link, family)
            if managed is not None and managed[2] != desired_signature:
                try:
                    await self._remove_user(uid)
                except Exception:
                    logger.exception("Could not replace changed Xray credential for %s", uid[:8])
                    continue
                managed = None
            if managed is None:
                try:
                    await self._add_user(uid, link, inbound_id)
                except Exception:
                    logger.exception("Could not add active Xray user %s", uid[:8])

    async def sync_all(self, links, inbounds=None) -> None:
        if not self.running:
            return
        links_ref = links if links is not None else self._links_ref
        inbounds_ref = inbounds if inbounds is not None else self._inbounds_ref
        if links_ref is None or inbounds_ref is None:
            return
        async with self._lock:
            await self._sync_users_locked(links_ref, inbounds_ref)

    async def _sync_loop(self, links, inbounds) -> None:
        while True:
            await asyncio.sleep(5)
            if not self.running:
                logger.error("Xray Core process is no longer running")
                return
            await self.sync_all(links, inbounds)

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
