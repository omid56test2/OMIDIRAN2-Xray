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
        self.assertIn('id="el-inbounds-list"', DASHBOARD_HTML)
        self.assertIn('id="el-select-all"', DASHBOARD_HTML)
        self.assertIn("function renderEditInboundChoices", DASHBOARD_HTML)
        self.assertIn("function toggleEditInboundSelectAll", DASHBOARD_HTML)
        self.assertIn("function saveEditLink", DASHBOARD_HTML)
        self.assertIn("user-card-inbounds", DASHBOARD_HTML)
        self.assertNotIn("async function addInboundToUser", DASHBOARD_HTML)
        self.assertNotIn("const profileMarkup=userProfiles.map", DASHBOARD_HTML)
        self.assertIn("'shadowsocks-ws':['Shadowsocks · WS'", DASHBOARD_HTML)
        self.assertNotIn('id="nl-inbound"', DASHBOARD_HTML)
        self.assertNotIn('onclick="createInbound()"', DASHBOARD_HTML)
        self.assertNotIn('onclick="editInbound(', DASHBOARD_HTML)
        self.assertNotIn('onclick="deleteInbound(', DASHBOARD_HTML)
        self.assertNotIn("async function createInbound()", DASHBOARD_HTML)
        self.assertNotIn("async function toggleInbound(", DASHBOARD_HTML)

    def test_user_editor_contains_account_fields_but_no_inbound_tuning(self):
        self.assertIn('id="el-custom-uid"', DASHBOARD_HTML)
        self.assertIn('id="el-token"', DASHBOARD_HTML)
        self.assertIn('id="el-exp"', DASHBOARD_HTML)
        self.assertIn('id="el-iplimit"', DASHBOARD_HTML)
        self.assertIn('id="el-speed"', DASHBOARD_HTML)
        self.assertNotIn('id="el-fp"', DASHBOARD_HTML)
        self.assertNotIn('id="el-alpn"', DASHBOARD_HTML)
        self.assertNotIn('id="el-port"', DASHBOARD_HTML)
        self.assertIn("function openEditUser", DASHBOARD_HTML)
        self.assertIn("async function saveEditLink", DASHBOARD_HTML)

    def test_user_card_is_compact_and_restores_account_level_actions(self):
        self.assertIn("user-account-summary", DASHBOARD_HTML)
        self.assertIn("user-card-inbounds", DASHBOARD_HTML)
        self.assertIn("user-card-actions", DASHBOARD_HTML)
        self.assertIn("user-subscription-row", DASHBOARD_HTML)
        self.assertIn("copyUserSubscription", DASHBOARD_HTML)
        self.assertIn("openUserSubscription", DASHBOARD_HTML)
        self.assertIn("showUserSubscriptionQR", DASHBOARD_HTML)
        self.assertIn("toggleUserActive", DASHBOARD_HTML)
        self.assertIn("resetUserUsage", DASHBOARD_HTML)
        self.assertIn("deleteUserGroup", DASHBOARD_HTML)
        self.assertIn("openEditUser", DASHBOARD_HTML)
        action_order = [
            DASHBOARD_HTML.index("copyUserSubscription('+safeSubUrlJs+')"),
            DASHBOARD_HTML.index("showUserSubscriptionQR('+safeSubUrlJs+','+safeLabelJs+')"),
            DASHBOARD_HTML.index("openUserSubscription('+safeSubUrlJs+')"),
            DASHBOARD_HTML.index("toggleUserActive('"),
            DASHBOARD_HTML.index("openEditUser('"),
            DASHBOARD_HTML.index("resetUserUsage('"),
            DASHBOARD_HTML.index("deleteUserGroup('"),
        ]
        self.assertEqual(action_order, sorted(action_order))
        self.assertNotIn("openEditLink(", DASHBOARD_HTML)
        self.assertNotIn("toggleActive(", DASHBOARD_HTML)
        self.assertNotIn("resetUsage(", DASHBOARD_HTML)
        self.assertNotIn("addInboundToUser(", DASHBOARD_HTML)
        self.assertNotIn("removeInboundFromUser(", DASHBOARD_HTML)
        self.assertNotIn("deleteLink(", DASHBOARD_HTML)

    def test_user_editor_uses_select_all_multi_inbound_picker_and_shared_operations(self):
        self.assertIn("Select All Inbounds", DASHBOARD_HTML)
        self.assertIn('name="el-inbounds"', DASHBOARD_HTML)
        self.assertIn("selectedIds.filter(id=>!currentIds.has(id))", DASHBOARD_HTML)
        self.assertIn("filter(id=>!selectedSet.has(id))", DASHBOARD_HTML)
        self.assertIn("reset_usage:true", DASHBOARD_HTML)
        self.assertIn("JSON.stringify({active:!!active})", DASHBOARD_HTML)

    def test_groups_management_ui_is_removed(self):
        self.assertNotIn('id="pg-subgroups"', DASHBOARD_HTML)
        self.assertNotIn('data-pg="subgroups"', DASHBOARD_HTML)
        self.assertNotIn('id="modal-links"', DASHBOARD_HTML)
        self.assertNotIn('id="modal-create-sub"', DASHBOARD_HTML)
        self.assertNotIn("async function loadSubs()", DASHBOARD_HTML)
        self.assertNotIn("async function saveSubLinks", DASHBOARD_HTML)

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
