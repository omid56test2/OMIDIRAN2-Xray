"""Exercise real VMess-WS, Trojan-WS and Shadowsocks-WS traffic through Xray Core.

The CI container runs the server Xray instance on loopback. This script starts a
second local Xray process as a client and verifies a SOCKS TCP stream reaches a
loopback echo server through each dynamic inbound.
"""
from __future__ import annotations

import json
import os
import socket
import socketserver
import struct
import subprocess
import tempfile
import threading
import time
from pathlib import Path


XRAY = os.environ.get("XRAY_BINARY", "/usr/local/bin/xray")
ECHO_PORT = 18088


class EchoHandler(socketserver.BaseRequestHandler):
    def handle(self):
        while True:
            data = self.request.recv(4096)
            if not data:
                return
            self.request.sendall(data)


def recv_exact(sock: socket.socket, length: int) -> bytes:
    chunks = bytearray()
    while len(chunks) < length:
        part = sock.recv(length - len(chunks))
        if not part:
            raise RuntimeError("SOCKS stream closed before the echo response completed")
        chunks.extend(part)
    return bytes(chunks)


def wait_for_port(port: int, process: subprocess.Popen, timeout: float = 12.0) -> None:
    deadline = time.monotonic() + timeout
    last_error = None
    while time.monotonic() < deadline:
        if process.poll() is not None:
            output = process.stdout.read().decode("utf-8", "replace") if process.stdout else ""
            raise RuntimeError(f"Xray client exited early (code {process.returncode}): {output[-2000:]}")
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                return
        except OSError as exc:
            last_error = exc
            time.sleep(0.1)
    raise RuntimeError(f"Xray SOCKS listener {port} did not start: {last_error}")


def run_protocol(name: str, server_port: int, path: str, client_settings: dict, socks_port: int) -> None:
    config = {
        "log": {"loglevel": "warning"},
        "inbounds": [{
            "tag": "smoke-socks",
            "listen": "127.0.0.1",
            "port": socks_port,
            "protocol": "socks",
            "settings": {"auth": "noauth", "udp": False},
        }],
        "outbounds": [{
            "tag": "smoke-proxy",
            "protocol": name,
            "settings": client_settings,
            "streamSettings": {
                "network": "ws",
                "security": "none",
                "wsSettings": {"path": path},
            },
        }],
    }

    handle = tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", suffix=".json", delete=False
    )
    config_path = Path(handle.name)
    process = None
    try:
        json.dump(config, handle)
        handle.close()
        process = subprocess.Popen(
            [XRAY, "run", "-config", str(config_path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        wait_for_port(socks_port, process)

        payload = (f"OMIDIRAN2-{name}-websocket-smoke-".encode("ascii") + bytes(range(64)))
        with socket.create_connection(("127.0.0.1", socks_port), timeout=8) as client:
            client.settimeout(8)
            client.sendall(b"\x05\x01\x00")
            if recv_exact(client, 2) != b"\x05\x00":
                raise RuntimeError(f"{name}: SOCKS5 authentication negotiation failed")

            request = (
                b"\x05\x01\x00\x01"
                + socket.inet_aton("127.0.0.1")
                + struct.pack("!H", ECHO_PORT)
            )
            client.sendall(request)
            response = recv_exact(client, 10)
            if response[0:2] != b"\x05\x00":
                raise RuntimeError(f"{name}: SOCKS5 CONNECT rejected: {response!r}")

            client.sendall(payload)
            echoed = recv_exact(client, len(payload))
            if echoed != payload:
                raise RuntimeError(f"{name}: echo payload mismatch")
        print(f"{name.upper()} WebSocket -> Xray -> TCP echo: ok")
    finally:
        if process is not None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
        config_path.unlink(missing_ok=True)


def main() -> None:
    echo = socketserver.ThreadingTCPServer(("127.0.0.1", ECHO_PORT), EchoHandler)
    echo.daemon_threads = True
    thread = threading.Thread(target=echo.serve_forever, daemon=True)
    thread.start()
    try:
        run_protocol(
            "vmess",
            10002,
            "/vmess-smoke",
            {
                # Xray 26.12.22 removed the legacy settings.vnext structure.
                "address": "127.0.0.1",
                "port": 10002,
                "id": "b831381d-6324-4d53-ad4f-8cda48b30812",
                "security": "auto",
                "email": "omid-smoke-vmess",
            },
            11080,
        )
        run_protocol(
            "trojan",
            10003,
            "/trojan-smoke",
            {
                # Xray 26.12.22 uses flat Trojan outbound settings.
                "address": "127.0.0.1",
                "port": 10003,
                "password": "omid-smoke-trojan-secret",
                "email": "omid-smoke-trojan",
            },
            11081,
        ),
        run_protocol(
            "shadowsocks",
            10004,
            "/shadowsocks-smoke",
            {
                "address": "127.0.0.1",
                "port": 10004,
                "method": "aes-256-gcm",
                "password": "omid-smoke-shadowsocks-user-secret",
                "email": "omid-smoke-shadowsocks",
            },
            11082,
        )
    finally:
        echo.shutdown()
        echo.server_close()


if __name__ == "__main__":
    main()
