"""Static and shell-syntax checks for the opt-in Telegram WEB proxy container stack."""
from __future__ import annotations

import shutil
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "run-container.sh"
DOCKERFILE = ROOT / "Dockerfile"


class WebProxyContainerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = SCRIPT.read_text(encoding="utf-8")
        cls.dockerfile = DOCKERFILE.read_text(encoding="utf-8")

    def test_container_supervisor_has_valid_bash_syntax(self):
        bash = shutil.which("bash")
        if not bash:
            self.skipTest("bash is unavailable on this test host")
        result = subprocess.run(
            [bash, "-n", str(SCRIPT)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_webproxy_is_opt_in_and_default_startup_is_unchanged(self):
        self.assertIn("WEBPROXY_ENABLED=0", self.dockerfile)
        self.assertIn('if ! truthy "${WEBPROXY_ENABLED:-0}"; then', self.script)
        self.assertIn("exec python main.py", self.script)

    def test_official_relay_and_mtproxy_binaries_are_built_and_copied(self):
        self.assertIn("telegramdesktop/tproxy-server", self.dockerfile)
        self.assertIn("TelegramMessenger/MTProxy", self.dockerfile)
        self.assertIn("COPY --from=tproxy-builder /out/tproxy-server /usr/local/bin/tproxy-server", self.dockerfile)
        self.assertIn("COPY --from=mtproxy-builder /out/mtproto-proxy /usr/local/bin/mtproto-proxy", self.dockerfile)
        self.assertIn("go test ./...", self.dockerfile)

    def test_private_backends_and_panel_upstream_use_loopback_only(self):
        self.assertIn('f"http://127.0.0.1:{os.environ[\'WEBPROXY_APP_PORT\']}"', self.script)
        self.assertIn('RELAY_PORT="${WEBPROXY_RELAY_PORT:-18080}"', self.script)
        self.assertIn('ADMIN_PORT="${WEBPROXY_ADMIN_PORT:-18081}"', self.script)
        self.assertIn('BACKEND_PORT="${WEBPROXY_BACKEND_PORT:-2398}"', self.script)
        self.assertIn('STATS_PORT="${WEBPROXY_STATS_PORT:-8888}"', self.script)
        self.assertIn('"127.0.0.1:{os.environ[\'WEBPROXY_APP_PORT\']}"', self.script)
        self.assertIn('f"127.0.0.1:{os.environ[\'WEBPROXY_RELAY_PORT\']}"', self.script)
        self.assertIn('f"127.0.0.1:{os.environ[\'WEBPROXY_ADMIN_PORT\']}"', self.script)

    def test_only_the_public_gateway_port_is_exposed(self):
        expose_lines = [
            line.strip() for line in self.dockerfile.splitlines()
            if line.strip().startswith("EXPOSE ")
        ]
        self.assertEqual(expose_lines, ["EXPOSE 8000"])
        for private_port in ("8100", "18080", "18081", "2398", "8888"):
            self.assertNotIn(f"EXPOSE {private_port}", self.dockerfile)

    def test_gateway_hides_access_uris_and_preserves_websocket_upgrade(self):
        self.assertIn("access_log off;", self.script)
        self.assertIn("proxy_set_header Upgrade \\$http_upgrade;", self.script)
        self.assertIn("proxy_set_header Connection \\$connection_upgrade;", self.script)
        self.assertIn("proxy_buffering off;", self.script)
        self.assertIn("proxy_request_buffering off;", self.script)

    def test_gateway_forwards_one_client_ip_to_the_reference_relay(self):
        self.assertIn("map \\$http_x_forwarded_for \\$webproxy_client_ip", self.script)
        self.assertIn("proxy_set_header X-Forwarded-For \\$webproxy_client_ip;", self.script)
        self.assertNotIn("proxy_add_x_forwarded_for", self.script)

    def test_private_relay_readiness_is_checked_before_public_gateway_starts(self):
        self.assertIn('curl --silent --fail "http://127.0.0.1:$ADMIN_PORT/readyz"', self.script)
        self.assertLess(self.script.index("relay_ready=1"), self.script.index("nginx -g 'daemon off;'"))


if __name__ == "__main__":
    unittest.main()
