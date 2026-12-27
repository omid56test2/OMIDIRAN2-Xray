"""Syntax checks for the inline JavaScript shipped in the dashboard HTML."""
from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from pages import DASHBOARD_HTML, LANG_CENTER_JS


class DashboardJavaScriptTests(unittest.TestCase):
    def test_inbounds_are_fixed_and_user_form_supports_multiple_protocol_profiles(self):
        self.assertIn('id="inbounds-grid"', DASHBOARD_HTML)
        self.assertIn("Protected Inbound Profiles", DASHBOARD_HTML)
        self.assertIn("Four fixed WebSocket profiles", DASHBOARD_HTML)
        self.assertIn('id="nl-inbounds-list"', DASHBOARD_HTML)
        self.assertIn('id="nl-client-uuid"', DASHBOARD_HTML)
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

    def test_add_user_form_uses_optional_client_uuid_and_balanced_sections(self):
        self.assertIn('class="cp-body cp-user-create"', DASHBOARD_HTML)
        self.assertIn('class="cp-user-layout"', DASHBOARD_HTML)
        self.assertIn('class="cp-limits-grid"', DASHBOARD_HTML)
        self.assertIn('id="nl-client-uuid"', DASHBOARD_HTML)
        self.assertIn('Client ID', DASHBOARD_HTML)
        self.assertIn('id="el-client-uuid"', DASHBOARD_HTML)
        self.assertIn('Telegram-ID-IRAN5090', DASHBOARD_HTML)
        self.assertIn('1–30 UTF-8 bytes', DASHBOARD_HTML)
        self.assertIn('inbound_ids,email:label,client_uuid,limit_value:val||0', DASHBOARD_HTML)
        self.assertNotIn('Xray Stats Tag', DASHBOARD_HTML)
        self.assertNotIn('nl-custom-uid', DASHBOARD_HTML)
        self.assertNotIn('el-custom-uid', DASHBOARD_HTML)
        start = DASHBOARD_HTML.index('<div class="cp-body cp-user-create">')
        end = DASHBOARD_HTML.index('<div class="cfg-grid" id="links-grid">', start)
        form = DASHBOARD_HTML[start:end]
        self.assertNotIn('<div class="cp-row', form)
        self.assertEqual(form.count('id="nl-client-uuid"'), 1)
        self.assertIn('id="nl-client-uuid"', form)
        self.assertIn('id="nl-create-submit"', form)

    def test_user_editor_contains_account_fields_but_no_inbound_tuning(self):
        self.assertIn('<label>Username</label><input class="fi" id="el-label"', DASHBOARD_HTML)
        self.assertNotIn('<label>Title</label><input class="fi" id="el-label"', DASHBOARD_HTML)
        self.assertIn('id="el-client-uuid"', DASHBOARD_HTML)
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
        self.assertIn("user-usage-expiry", DASHBOARD_HTML)
        self.assertIn("user-usage-track", DASHBOARD_HTML)
        self.assertIn("user-expiry-value", DASHBOARD_HTML)
        self.assertIn("Traffic used", DASHBOARD_HTML)
        self.assertIn("Days remaining", DASHBOARD_HTML)
        self.assertIn("aria-valuetext", DASHBOARD_HTML)
        self.assertNotIn('<div class="user-subscription-row">', DASHBOARD_HTML)
        self.assertIn("copyUserSubscription", DASHBOARD_HTML)
        self.assertIn("openUserSubscription", DASHBOARD_HTML)
        self.assertIn("showUserSubscriptionQR", DASHBOARD_HTML)
        self.assertIn("toggleUserActive", DASHBOARD_HTML)
        self.assertIn("resetUserUsage", DASHBOARD_HTML)
        self.assertIn("deleteUserGroup", DASHBOARD_HTML)
        self.assertIn("openEditUser", DASHBOARD_HTML)
        actions_start = DASHBOARD_HTML.index('<div class="user-card-actions">')
        actions_end = DASHBOARD_HTML.index("</div></article>", actions_start)
        actions = DASHBOARD_HTML[actions_start:actions_end]
        action_order = [
            actions.index('onclick="openUserSubscription('),
            actions.index('onclick="copyUserSubscription('),
            actions.index('onclick="showUserSubscriptionQR('),
            actions.index('onclick="openEditUser('),
            actions.index('onclick="resetUserUsage('),
            actions.index('onchange="toggleUserActive('),
            actions.index('onclick="deleteUserGroup('),
        ]
        self.assertEqual(action_order, sorted(action_order))
        self.assertIn('role="switch"', actions)
        self.assertIn('class="user-status-switch"', actions)
        self.assertIn('class="user-switch-track"', actions)
        self.assertNotIn('onclick="toggleUserActive(', actions)
        self.assertIn('ti ti-refresh', actions)
        self.assertIn(".user-status-switch input:checked + .user-switch-track", DASHBOARD_HTML)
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

    def test_admin_credentials_use_current_and_new_account_steps(self):
        for field in (
            'id="cp-current-user"',
            'id="cp-current-password"',
            'id="cp-new-user"',
            'id="cp-new-password"',
        ):
            self.assertIn(field, DASHBOARD_HTML)
        self.assertIn('current_username:currentUser', DASHBOARD_HTML)
        self.assertIn('current_password:currentPassword', DASHBOARD_HTML)
        self.assertIn('new_username:newUser', DASHBOARD_HTML)
        self.assertIn('new_password:newPassword', DASHBOARD_HTML)
        self.assertNotIn('cp-confirm-password', DASHBOARD_HTML)
        self.assertNotIn('CONFIRM NEW PASSWORD', DASHBOARD_HTML)
        self.assertIn('newPassword.length<8', DASHBOARD_HTML)
        self.assertNotIn('id="cp-user"', DASHBOARD_HTML)
        self.assertNotIn('id="cp-cur"', DASHBOARD_HTML)
        self.assertNotIn('id="cp-new"', DASHBOARD_HTML)

    def test_new_admin_and_connection_labels_are_in_translation_dictionary_before_rules(self):
        shared_rules = LANG_CENTER_JS.index("const OMID_EN_RULES = Object.entries(OMID_EN_TO_FA)")
        shared_phrases = (
            "Current Account",
            "New Account Credentials",
            "Connected Users",
            "Live Session Traffic",
            "Account traffic used",
            "Session traffic may reset on reconnect",
            "Inbounds",
        )
        for phrase in shared_phrases:
            self.assertLess(LANG_CENTER_JS.index(phrase), shared_rules)

        # The Dashboard has its own local dictionary as well. Locate its
        # nearest mapping block instead of matching earlier visible HTML text.
        exact_index = DASHBOARD_HTML.index("const OMID_EXACT_FA=")
        local_map_start = DASHBOARD_HTML.rfind("Object.assign(OMID_EN_TO_FA, {", 0, exact_index)
        self.assertGreaterEqual(local_map_start, 0)
        local_rules = DASHBOARD_HTML.index(
            "const OMID_EN_RULES = Object.entries(OMID_EN_TO_FA)", exact_index
        )
        for phrase in shared_phrases:
            self.assertLess(DASHBOARD_HTML.index(phrase, local_map_start), local_rules)
        self.assertIn("return (Date.parse(b.connected_at||'')||0)-(Date.parse(a.connected_at||'')||0)", DASHBOARD_HTML)

    def test_connections_monitor_shows_stable_account_usage_and_live_sessions(self):
        for field in (
            'id="ch-count"',
            'id="ch-users"',
            'id="ch-traffic"',
            'id="ch-avgdur"',
            'id="ch-uniq"',
            'id="conns-search"',
            'id="conns-protocol-filter"',
            'id="conns-sort"',
            'id="conns-last-updated"',
            'id="conns-visible-count"',
        ):
            self.assertIn(field, DASHBOARD_HTML)
        self.assertIn('let connectionRequestSequence=0', DASHBOARD_HTML)
        self.assertIn('const requestId=++connectionRequestSequence', DASHBOARD_HTML)
        self.assertIn('Array.isArray(d.sessions)', DASHBOARD_HTML)
        self.assertIn('user_used_bytes', DASHBOARD_HTML)
        self.assertIn('Account traffic used', DASHBOARD_HTML)
        self.assertIn('This session', DASHBOARD_HTML)
        self.assertIn('Session traffic may reset on reconnect', DASHBOARD_HTML)
        self.assertNotIn('parseBytesFmt(', DASHBOARD_HTML)

    def test_groups_management_ui_is_removed(self):
        self.assertNotIn('id="pg-subgroups"', DASHBOARD_HTML)
        self.assertNotIn('data-pg="subgroups"', DASHBOARD_HTML)
        self.assertNotIn('id="modal-links"', DASHBOARD_HTML)
        self.assertNotIn('id="modal-create-sub"', DASHBOARD_HTML)
        self.assertNotIn("async function loadSubs()", DASHBOARD_HTML)
        self.assertNotIn("async function saveSubLinks", DASHBOARD_HTML)

    def test_protocol_badges_use_a_balanced_four_color_palette(self):
        self.assertIn("'vless-ws':['VLESS · WS','pc-ws']", DASHBOARD_HTML)
        self.assertIn("'vmess-ws':['VMess · WS','pc-vmess']", DASHBOARD_HTML)
        self.assertIn("'trojan-ws':['Trojan · WS','pc-trojan']", DASHBOARD_HTML)
        self.assertIn("'shadowsocks-ws':['Shadowsocks · WS','pc-shadowsocks']", DASHBOARD_HTML)
        self.assertIn(".pc-vmess{background:rgba(139,92,246,.14);color:#A78BFA}", DASHBOARD_HTML)
        self.assertIn(".pc-shadowsocks{background:rgba(20,184,166,.14);color:#2DD4BF}", DASHBOARD_HTML)
        self.assertIn("backgroundColor:['#3B82F6','#A78BFA','#F87171','#2DD4BF']", DASHBOARD_HTML)

    def test_add_user_is_opened_from_the_users_header_in_a_modal(self):
        self.assertIn('id="users-add-user-btn"', DASHBOARD_HTML)
        self.assertIn('onclick="openCreateUser()"', DASHBOARD_HTML)
        self.assertIn('id="modal-create-user"', DASHBOARD_HTML)
        self.assertIn('role="dialog" aria-modal="true"', DASHBOARD_HTML)
        self.assertIn("function openCreateUser()", DASHBOARD_HTML)
        self.assertIn("closeModal('modal-create-user')", DASHBOARD_HTML)
        self.assertIn("'Inbounds':'اینباندها'", DASHBOARD_HTML)
        modal_start = DASHBOARD_HTML.index('id="modal-create-user"')
        modal_end = DASHBOARD_HTML.index('id="modal-edit-link"', modal_start)
        modal_markup = DASHBOARD_HTML[modal_start:modal_end]
        self.assertIn('class="cp-body cp-user-create"', modal_markup)
        self.assertIn('id="nl-create-submit"', modal_markup)
        users_start = DASHBOARD_HTML.index('<section class="pg" id="pg-users">')
        users_end = DASHBOARD_HTML.index('<section class="pg" id="pg-connections">', users_start)
        users_page = DASHBOARD_HTML[users_start:users_end]
        self.assertNotIn('class="create-panel"', users_page)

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
