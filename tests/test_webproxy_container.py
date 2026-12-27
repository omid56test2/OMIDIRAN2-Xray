"""Static and shell-syntax checks for the Telegram WEB proxy container stack."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from public_host import configured_public_host


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "run-container.sh"
DOCKERFILE = ROOT / "Dockerfile"
HOST_DETECTOR = ROOT / "scripts" / "detect-public-host.py"
NAT_DETECTOR = ROOT / "scripts" / "detect-mtproxy-nat.sh"
PORT_ALLOCATOR = ROOT / "scripts" / "resolve-webproxy-ports.sh"
WORKFLOW = ROOT / ".github" / "workflows" / "webproxy-container.yml"


class WebProxyContainerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = SCRIPT.read_text(encoding="utf-8")
        cls.main = (ROOT / "main.py").read_text(encoding="utf-8")
        cls.nat_detector = NAT_DETECTOR.read_text(encoding="utf-8")
        cls.dockerfile = DOCKERFILE.read_text(encoding="utf-8")
        cls.workflow = WORKFLOW.read_text(encoding="utf-8")
        cls.port_allocator = PORT_ALLOCATOR.read_text(encoding="utf-8")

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

        nat_result = subprocess.run(
            [bash, "-n", str(NAT_DETECTOR)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(nat_result.returncode, 0, nat_result.stderr)

    def test_webproxy_starts_by_default_and_can_be_explicitly_disabled(self):
        self.assertIn("WEBPROXY_ENABLED=1", self.dockerfile)
        self.assertIn('WEBPROXY_ENABLED="${WEBPROXY_ENABLED:-1}"', self.script)
        self.assertIn('WEBPROXY_NATIVE_RELAY="${WEBPROXY_NATIVE_RELAY:-0}"', self.script)
        self.assertIn('if ! truthy "$WEBPROXY_ENABLED"; then', self.script)
        self.assertIn("exec python main.py", self.script)
        self.assertIn("python3 /app/scripts/detect-public-host.py", self.script)
        self.assertIn('export PUBLIC_HOSTNAME="$PUBLIC_HOST"', self.script)

    def test_public_hostname_is_detected_from_altare_and_railway_metadata(self):
        env = {"PATH": os.environ.get("PATH", "")}
        env["ALTARE_URL"] = "https://my-app-ywze.go.altare.global"
        result = subprocess.run(
            [sys.executable, str(HOST_DETECTOR)],
            cwd=ROOT, env=env, capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "my-app-ywze.go.altare.global")

        # Altare may expose its regional node URL through ALTARE_URL.
        # Never mistake that internal hostname/port for the public app domain.
        env = {"PATH": os.environ.get("PATH", ""), "ALTARE_URL": "https://nl-ams05.altare.global:28943"}
        result = subprocess.run(
            [sys.executable, str(HOST_DETECTOR)],
            cwd=ROOT, env=env, capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "omid-iran.go.altare.global")

        env = {"PATH": os.environ.get("PATH", ""), "ALTARE_PUBLIC_DOMAIN": "custom.go.altare.global"}
        result = subprocess.run(
            [sys.executable, str(HOST_DETECTOR)],
            cwd=ROOT, env=env, capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "custom.go.altare.global")

        env = {"PATH": os.environ.get("PATH", ""), "RAILWAY_PUBLIC_DOMAIN": "panel.example.up.railway.app"}
        result = subprocess.run(
            [sys.executable, str(HOST_DETECTOR)],
            cwd=ROOT, env=env, capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "panel.example.up.railway.app")

    def test_canonical_public_host_beats_regional_request_fallbacks(self):
        self.assertEqual(
            configured_public_host({
                "PUBLIC_HOSTNAME": "https://omid-iran.go.altare.global:443/",
                "RAILWAY_PUBLIC_DOMAIN": "nl-ams05.altare.global:28943",
            }),
            "omid-iran.go.altare.global",
        )
        self.assertEqual(
            configured_public_host({"WEBPROXY_PUBLIC_HOSTNAME": "proxy.example.com"}),
            "proxy.example.com",
        )

    def test_panel_and_public_origins_use_canonical_host_before_request_headers(self):
        self.assertIn("from public_host import configured_public_host", self.main)
        self.assertIn('"host": configured_public_host() or "localhost"', self.main)
        get_host = self.main.split("def get_host(", 1)[1].split("def get_scheme(", 1)[0]
        get_origin = self.main.split("def get_public_origin(", 1)[1].split("def generate_uuid(", 1)[0]
        self.assertLess(get_host.index("configured_public_host()"), get_host.index("if request is not None:"))
        self.assertLess(get_origin.index("configured_public_host()"), get_origin.index("if request is not None:"))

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
        self.assertIn("scripts/resolve-webproxy-ports.sh", self.workflow)
        self.assertIn("scripts/detect-mtproxy-nat.sh", self.workflow)
        self.assertIn("public_host.py", self.workflow)
        self.assertIn("http://127.0.0.1:8081/readyz", self.workflow)
        self.assertIn("http://127.0.0.1:8888/stats", self.workflow)
        self.assertIn("socket.create_connection(('127.0.0.1', 2398), 3)", self.workflow)

    def test_official_relay_and_mtproxy_binaries_are_built_and_copied(self):
        self.assertIn("telegramdesktop/tproxy-server", self.dockerfile)
        self.assertIn("TelegramMessenger/MTProxy", self.dockerfile)
        self.assertIn("COPY --from=tproxy-builder /out/tproxy-server /usr/local/bin/tproxy-server", self.dockerfile)
        self.assertIn("COPY --from=mtproxy-builder /out/mtproto-proxy /usr/local/bin/mtproto-proxy", self.dockerfile)
        self.assertIn("go test ./...", self.dockerfile)

    def _resolve_ports(self, extra_env=None):
        bash = shutil.which("bash")
        if not bash:
            self.skipTest("bash is unavailable on this test host")
        env = {"PATH": os.environ.get("PATH", "")}
        env.update(extra_env or {})
        command = (
            'source "$1"; '
            'resolve_webproxy_ports || exit $?; '
            'printf "%s\n" "$PUBLIC_PORT" "$APP_PORT" "$RELAY_PORT" '
            '"$ADMIN_PORT" "$BACKEND_PORT" "$STATS_PORT"'
        )
        return subprocess.run(
            [bash, "-c", command, "port-test", str(PORT_ALLOCATOR)],
            cwd=ROOT, env=env, capture_output=True, text=True, check=False,
        )

    def test_internal_ports_avoid_altare_public_port_8080(self):
        result = self._resolve_ports({"PORT": "8080"})
        self.assertEqual(result.returncode, 0, result.stderr)
        ports = [int(value) for value in result.stdout.splitlines()]
        self.assertEqual(ports[0], 8080)
        self.assertEqual(len(ports), len(set(ports)))
        self.assertEqual(ports[2], 18000)  # relay gets an automatic private fallback
        self.assertEqual(ports[1], 8100)
        self.assertEqual(ports[3:], [8081, 2398, 8888])

    def test_standard_public_port_keeps_preferred_internal_ports(self):
        result = self._resolve_ports({"PORT": "8000"})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            [int(value) for value in result.stdout.splitlines()],
            [8000, 8100, 8080, 8081, 2398, 8888],
        )

    def test_explicit_internal_port_collision_fails_with_clear_error(self):
        result = self._resolve_ports({
            "PORT": "8080",
            "WEBPROXY_RELAY_PORT": "8080",
        })
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("configured port 8080 for relay conflicts with public", result.stderr)

    def test_private_backends_and_panel_upstream_use_loopback_only(self):
        self.assertIn('APP_PORT|app|WEBPROXY_APP_PORT|8100', self.port_allocator)
        self.assertIn('RELAY_PORT|relay|WEBPROXY_RELAY_PORT|8080', self.port_allocator)
        self.assertIn('ADMIN_PORT|admin|WEBPROXY_ADMIN_PORT|8081', self.port_allocator)
        self.assertIn('BACKEND_PORT|mtproxy|WEBPROXY_BACKEND_PORT|2398', self.port_allocator)
        self.assertIn('STATS_PORT|stats|WEBPROXY_STATS_PORT|8888', self.port_allocator)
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

    def test_mtproxy_dropped_privilege_can_read_only_bootstrap_files(self):
        # The daemon runs as nobody; the parent must be traversable and only
        # its Telegram secret/routing files are handed to that account.
        self.assertIn('chown nobody:nogroup "$PROXY_SECRET_FILE" "$PROXY_CONFIG_FILE"', self.script)
        self.assertIn('chmod 711 "$WEBPROXY_DIR"', self.script)
        self.assertIn('chmod 600 "$PROXY_SECRET_FILE" "$PROXY_CONFIG_FILE"', self.script)
        self.assertIn('args=(/usr/local/bin/mtproto-proxy -u nobody', self.script)
        self.assertIn('-M 1 -c 512 -C 512)', self.script)
        self.assertIn('args+=(--http-stats --aes-pwd "$PROXY_SECRET_FILE"', self.script)
        self.assertIn('args+=(--nat-info "$WEBPROXY_NAT_INFO")', self.script)
        self.assertIn('args+=("$PROXY_CONFIG_FILE")', self.script)
        self.assertLess(
            self.script.index('args+=(--nat-info "$WEBPROXY_NAT_INFO")'),
            self.script.index('args+=("$PROXY_CONFIG_FILE")'),
        )
        self.assertIn('bash /app/scripts/detect-mtproxy-nat.sh', self.script)
        self.assertIn("iproute2", self.dockerfile)
        self.assertNotIn('-C 4096', self.script)
        self.assertIn('MTProxy exited during startup', self.script)
        self.assertIn('sed -E \'s/[[:xdigit:]]{32,}/[redacted-hex]/g\'', self.script)

    def test_gateway_hides_access_uris_and_preserves_websocket_upgrade(self):
        self.assertIn("access_log off;", self.script)
        self.assertIn("proxy_set_header Upgrade \\$http_upgrade;", self.script)
        self.assertIn("proxy_set_header Connection \\$connection_upgrade;", self.script)
        self.assertIn("proxy_set_header Host $PUBLIC_HOST;", self.script)
        self.assertIn("proxy_set_header X-Forwarded-Host $PUBLIC_HOST;", self.script)
        self.assertNotIn("proxy_set_header Host \\$http_host;", self.script)
        self.assertIn("proxy_buffering off;", self.script)
        self.assertIn("proxy_request_buffering off;", self.script)

    def test_gateway_forwards_one_client_ip_to_the_reference_relay(self):
        self.assertIn("map \\$http_x_forwarded_for \\$webproxy_client_ip", self.script)
        self.assertIn("proxy_set_header X-Forwarded-For \\$webproxy_client_ip;", self.script)
        self.assertNotIn("proxy_add_x_forwarded_for", self.script)


    def test_dashboard_routes_bypass_restarting_webproxy_relay(self):
        self.assertIn("map \\$arg_bridge \\$webproxy_root_upstream", self.script)
        self.assertIn("default 127.0.0.1:$APP_PORT;", self.script)
        self.assertIn('NATIVE_ROOT_UPSTREAM="$RELAY_PORT"', self.script)
        self.assertIn('NATIVE_API_UPSTREAM="$RELAY_PORT"', self.script)
        self.assertIn('NATIVE_ROOT_UPSTREAM="$APP_PORT"', self.script)
        self.assertIn("~.+ 127.0.0.1:$NATIVE_ROOT_UPSTREAM;", self.script)
        self.assertIn("location = / {", self.script)
        self.assertIn("proxy_pass http://\\$webproxy_root_upstream;", self.script)
        self.assertIn("location ^~ /api/v1/ {", self.script)
        self.assertIn("location / {", self.script)
        self.assertIn("proxy_pass http://127.0.0.1:$APP_PORT;", self.script)

    def test_native_mode_uses_one_fixed_backend_secret_without_starting_go_relay(self):
        self.assertIn('BACKEND_SECRET_FILE="$WEBPROXY_DIR/backend-secret"', self.script)
        self.assertIn('WEBPROXY_BACKEND_SECRET_FILE="$BACKEND_SECRET_FILE"', self.script)
        self.assertIn('args+=(-S "$BACKEND_SECRET")', self.script)
        self.assertIn('if truthy "$WEBPROXY_NATIVE_RELAY"; then', self.script)
        self.assertIn('if ! truthy "$WEBPROXY_NATIVE_RELAY"; then', self.script)
        self.assertIn('NATIVE_API_UPSTREAM="$APP_PORT"', self.script)
        self.assertIn('WEBPROXY_NATIVE_RELAY', self.main)
        self.assertIn('fastapi-native-mtproxy-bridge', self.main)
        self.assertIn('native_twp.SessionRegistry', self.main)
        self.assertIn('await _drop_native_webproxy_user(user_id, "webproxy_unassigned")', self.main)
        self.assertIn('await registry.drop_user(user_id, "user_no_longer_authorized")', self.main)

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


    def _run_nat_detector(self, local_ip="172.18.0.5", public_ip="8.8.8.8", override=""):
        with tempfile.TemporaryDirectory() as temporary:
            bin_dir = Path(temporary)
            ip_command = bin_dir / "ip"
            curl_command = bin_dir / "curl"
            ip_command.write_text(
                "#!/bin/sh\n"
                'printf "149.154.175.50 via 172.18.0.1 dev eth0 src %s uid 0\n" "$MOCK_LOCAL_IP"\n',
                encoding="utf-8",
            )
            curl_command.write_text(
                "#!/bin/sh\n"
                'if [ -n "${MOCK_PUBLIC_IP:-}" ]; then printf "%s\n" "$MOCK_PUBLIC_IP"; exit 0; fi\n'
                "exit 22\n",
                encoding="utf-8",
            )
            ip_command.chmod(0o755)
            curl_command.chmod(0o755)
            env = {
                "PATH": str(bin_dir) + os.pathsep + os.environ.get("PATH", ""),
                "MOCK_LOCAL_IP": local_ip,
                "MOCK_PUBLIC_IP": public_ip,
            }
            if override:
                env["WEBPROXY_NAT_INFO"] = override
            return subprocess.run(
                ["bash", str(NAT_DETECTOR)],
                cwd=ROOT, env=env, capture_output=True, text=True, check=False,
            )

    def test_mtproxy_nat_detection_maps_container_ip_to_public_egress_ip(self):
        result = self._run_nat_detector()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "172.18.0.5:8.8.8.8")

    def test_mtproxy_nat_detection_returns_empty_for_direct_public_route(self):
        result = self._run_nat_detector(local_ip="8.8.8.8", public_ip="8.8.8.8")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "")

    def test_mtproxy_nat_detection_fails_closed_when_private_route_has_no_public_ip(self):
        result = self._run_nat_detector(local_ip="172.18.0.5", public_ip="")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("public egress IPv4 could not be detected", result.stderr)
        self.assertIn("WEBPROXY_NAT_INFO=172.18.0.5:<public-ip>", result.stderr)

    def test_mtproxy_nat_override_is_validated_and_used(self):
        result = self._run_nat_detector(
            local_ip="172.18.0.5", public_ip="", override="172.18.0.5:8.8.8.8"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "172.18.0.5:8.8.8.8")
        invalid = self._run_nat_detector(override="not-an-ip:8.8.8.8")
        self.assertNotEqual(invalid.returncode, 0)
        self.assertIn("invalid local IPv4", invalid.stderr)

if __name__ == "__main__":
    unittest.main()
