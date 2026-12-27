"""Syntax checks for the inline JavaScript shipped in the dashboard HTML."""
from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from pages import DASHBOARD_HTML


class DashboardJavaScriptTests(unittest.TestCase):
    def test_inbounds_are_fixed_and_user_form_supports_multiple_protocol_profiles(self):
        self.assertIn('id="inbounds-grid"', DASHBOARD_HTML)
        self.assertIn("Protected Inbound Profiles", DASHBOARD_HTML)
        self.assertIn("Four fixed WebSocket profiles", DASHBOARD_HTML)
        self.assertIn('id="nl-inbounds-list"', DASHBOARD_HTML)
        self.assertIn('id="nl-custom-uid"', DASHBOARD_HTML)
        self.assertIn("async function addInboundToUser", DASHBOARD_HTML)
        self.assertIn("user-group-profiles", DASHBOARD_HTML)
        self.assertIn("'shadowsocks-ws':['Shadowsocks · WS'", DASHBOARD_HTML)
        self.assertNotIn('id="nl-inbound"', DASHBOARD_HTML)
        self.assertNotIn('onclick="createInbound()"', DASHBOARD_HTML)
        self.assertNotIn('onclick="editInbound(', DASHBOARD_HTML)
        self.assertNotIn('onclick="deleteInbound(', DASHBOARD_HTML)
        self.assertNotIn("async function createInbound()", DASHBOARD_HTML)
        self.assertNotIn("async function toggleInbound(", DASHBOARD_HTML)

    def test_inbound_settings_are_hidden_from_user_edit_and_profile_removal_is_grouped(self):
        self.assertIn('id="el-inbound-tuning"', DASHBOARD_HTML)
        self.assertIn('id="el-port-wrap"', DASHBOARD_HTML)
        self.assertIn('id="el-inbound-lock-note"', DASHBOARD_HTML)
        self.assertIn("tuning.style.display=inboundManaged?'none':''", DASHBOARD_HTML)
        self.assertIn("if(!inboundManaged)Object.assign(body,{fingerprint,alpn,port})", DASHBOARD_HTML)
        self.assertIn("removeInboundFromUser", DASHBOARD_HTML)
        self.assertIn("/inbounds/'+encodeURIComponent(inboundId)", DASHBOARD_HTML)
        self.assertNotIn("onclick=\"deleteLink('${l.uuid}')\"", DASHBOARD_HTML)

    def test_all_new_protocols_are_named_in_the_dashboard(self):
        for label in (
            "VLESS · WS",
            "VMess · WS",
            "Trojan · WS",
            "Shadowsocks · WS",
        ):
            self.assertIn(label, DASHBOARD_HTML)
        self.assertIn("Default Client Link", DASHBOARD_HTML)
        self.assertIn("Xray Core · 4 WS profiles", DASHBOARD_HTML)

    def test_inline_scripts_parse_with_node(self):
        node = shutil.which("node")
        self.assertIsNotNone(node, "Node.js is required for dashboard JavaScript checks.")

        scripts = []
        pattern = re.compile(r"<script\b([^>]*)>(.*?)</script\s*>", re.IGNORECASE | re.DOTALL)
        for match in pattern.finditer(DASHBOARD_HTML):
            attrs, body = match.group(1), match.group(2)
            if re.search(r"\bsrc\s*=", attrs, re.IGNORECASE):
                continue
            type_match = re.search(r"""\btype\s*=\s*["']([^"']+)["']""", attrs, re.IGNORECASE)
            if type_match and type_match.group(1).lower() not in {
                "text/javascript", "application/javascript", "module"
            }:
                continue
            if body.strip():
                scripts.append(body)

        self.assertTrue(scripts, "No inline JavaScript blocks were found in DASHBOARD_HTML.")

        for index, script in enumerate(scripts, start=1):
            with self.subTest(script_block=index):
                with tempfile.NamedTemporaryFile(
                    mode="w", encoding="utf-8", suffix=".js", delete=False
                ) as handle:
                    handle.write(script)
                    js_path = Path(handle.name)
                try:
                    result = subprocess.run(
                        [node, "--check", str(js_path)],
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertEqual(
                        result.returncode,
                        0,
                        f"Inline script block {index} failed Node syntax check:\n"
                        f"{result.stdout}\n{result.stderr}",
                    )
                finally:
                    js_path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
