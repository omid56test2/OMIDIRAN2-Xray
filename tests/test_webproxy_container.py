"""Static and shell-syntax checks for the Telegram WEB proxy container stack."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "run-container.sh"
DOCKERFILE = ROOT / "Dockerfile"
HOST_DETECTOR = ROOT / "scripts" / "detect-public-host.py"
WORKFLOW = ROOT / ".github" / "workflows" / "webproxy-container.yml"


class WebProxyContainerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = SCRIPT.read_text(encoding="utf-8")
        cls.dockerfile = DOCKERFILE.read_text(encoding="utf-8")
        cls.workflow = WORKFLOW.read_text(encoding="utf-8")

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

    def test_webproxy_starts_by_default_and_can_be_explicitly_disabled(self):
        self.assertIn("WEBPROXY_ENABLED=1", self.dockerfile)
        self.assertIn('WEBPROXY_ENABLED="${WEBPROXY_ENABLED:-1}"', self.script)
        self.assertIn('if ! truthy "$WEBPROXY_ENABLED"; then', self.script)
        self.assertIn("exec python main.py", self.script)
        self.assertIn("python3 /app/scripts/detect-public-host.py", self.script)

    def test_public_hostname_is_detected_from_altare_and_railway_metadata(self):
        env = {"PATH": os.environ.get("PATH", "")}
        env["ALTARE_URL"] = "https://my-app-ywze.go.altare.global"
        result = subprocess.run(
            [sys.executable, str(HOST_DETECTOR)],
            cwd=ROOT, env=env, capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "my-app-ywze.go.altare.global")

        env = {"PATH": os.environ.get("PATH", ""), "RAILWAY_PUBLIC_DOMAIN": "panel.example.up.railway.app"}
        result = subprocess.run(
            [sys.executable, str(HOST_DETECTOR)],
            cwd=ROOT, env=env, capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "panel.example.up.railway.app")

    def test_explicit_hostname_override_has_priority_and_is_normalized(self):
        env = {
            "PATH": os.environ.get("PATH", ""),
            "WEBPROXY_PUBLIC_HOSTNAME": "https://proxy.example.com/",
            "ALTARE_URL": "https://default.go.altare.global",
        }
        result = subprocess.run(
            [sys.executable, str(HOST_DETECTOR)],
            cwd=ROOT, env=env, capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "proxy.example.com")

    def test_verified_image_is_published_to_ghcr_after_smoke_test(self):
        self.assertIn("packages: write", self.workflow)
        self.assertIn("secrets.GITHUB_TOKEN", self.workflow)
        self.assertIn("ghcr.io/omid56test2/omidiran2-xray", self.workflow)
        self.assertIn('IMMUTABLE_TAG="sha-${GITHUB_SHA}"', self.workflow)
        self.assertIn('"${IMAGE}:local-preview"', self.workflow)
        self.assertIn('docker push "${IMAGE}:${IMMUTABLE_TAG}"', self.workflow)
        self.assertIn('docker push "${IMAGE}:local-preview"', self.workflow)
        self.assertIn("github.event_name == 'workflow_dispatch'", self.workflow)
        self.assertLess(
            self.workflow.index("name: Smoke test unchanged default panel startup"),
            self.workflow.index("name: Publish tested image to GitHub Container Registry"),
        )
        self.assertIn("scripts/detect-public-host.py", self.workflow)

    def test_official_relay_and_mtproxy_binaries_are_built_and_copied(self):
        self.assertIn("telegramdesktop/tproxy-server", self.dockerfile)
        self.assertIn("TelegramMessenger/MTProxy", self.dockerfile)
        self.assertIn("COPY --from=tproxy-builder /out/tproxy-server /usr/local/bin/tproxy-server", self.dockerfile)
        self.assertIn("COPY --from=mtproxy-builder /out/mtproto-proxy /usr/local/bin/mtproto-proxy", self.dockerfile)
        self.assertIn("go test ./...", self.dockerfile)

    def test_private_backends_and_panel_upstream_use_loopback_only(self):
        self.assertIn('APP_PORT="${WEBPROXY_APP_PORT:-8100}"', self.script)
        self.assertIn('RELAY_PORT="${WEBPROXY_RELAY_PORT:-8080}"', self.script)
        self.assertIn('ADMIN_PORT="${WEBPROXY_ADMIN_PORT:-8081}"', self.script)
        self.assertIn('BACKEND_PORT="${WEBPROXY_BACKEND_PORT:-2398}"', self.script)
        self.assertIn('STATS_PORT="${WEBPROXY_STATS_PORT:-8888}"', self.script)
        self.assertIn('f"http://127.0.0.1:{os.environ[\'WEBPROXY_APP_PORT\']}"', self.script)
        self.assertIn('f"127.0.0.1:{os.environ[\'WEBPROXY_RELAY_PORT\']}"', self.script)
        self.assertIn('f"127.0.0.1:{os.environ[\'WEBPROXY_ADMIN_PORT\']}"', self.script)

    def test_only_the_public_gateway_port_is_exposed(self):
        expose_lines = [
            line.strip() for line in self.dockerfile.splitlines()
            if line.strip().startswith("EXPOSE ")
        ]
        self.assertEqual(expose_lines, ["EXPOSE 8000"])
        for private_port in ("8100", "8080", "8081", "2398", "8888"):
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


    def test_profile_changes_reload_only_the_webproxy_children(self):
        self.assertIn('trap handle_reload USR1', self.script)
        self.assertIn('RELOAD_REQUEST_FILE="$WEBPROXY_DIR/reload.request"', self.script)
        self.assertIn('RELOAD_STATUS_FILE="$WEBPROXY_DIR/reload.status"', self.script)
        self.assertIn("publish_reload_status()", self.script)
        self.assertIn('reload_webproxy_services "$request_id"', self.script)
        self.assertIn('stop_child "$RELAY_PID"', self.script)
        self.assertIn('stop_child "$MTPROXY_PID"', self.script)
        self.assertNotIn('stop_child "$APP_PID"', self.script)

    def test_private_relay_readiness_is_checked_before_public_gateway_starts(self):
        self.assertIn('curl --silent --fail "http://127.0.0.1:$ADMIN_PORT/readyz"', self.script)
        self.assertIn('if curl --silent --fail "http://127.0.0.1:$ADMIN_PORT/readyz"', self.script)
        self.assertLess(self.script.index('if curl --silent --fail "http://127.0.0.1:$ADMIN_PORT/readyz"'), self.script.index("nginx -g 'daemon off;'"))


if __name__ == "__main__":
    unittest.main()
