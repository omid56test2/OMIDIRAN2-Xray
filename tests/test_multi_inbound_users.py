"""Integration tests for the fixed Inbounds and multi-profile Users API."""
from __future__ import annotations

import base64
import json
import re
import tempfile
import unittest
from unittest.mock import AsyncMock, patch
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from fastapi import HTTPException
from starlette.requests import Request

import main
from inbound_registry import BUILTIN_INBOUND_IDS, ensure_builtin_inbounds


def make_request(payload: dict | None = None, method: str = "POST") -> Request:
    body = json.dumps(payload or {}).encode("utf-8")
    consumed = False

    async def receive():
        nonlocal consumed
        if not consumed:
            consumed = True
            return {"type": "http.request", "body": body, "more_body": False}
        return {"type": "http.disconnect"}

    scope = {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": "1.1",
        "method": method,
        "scheme": "https",
        "path": "/api/test",
        "raw_path": b"/api/test",
        "query_string": b"",
        "headers": [
            (b"host", b"staging.example.test"),
            (b"content-type", b"application/json"),
        ],
        "client": ("127.0.0.1", 12345),
        "server": ("staging.example.test", 443),
    }
    return Request(scope, receive)


class MultiInboundUsersApiTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.original_links = dict(main.LINKS)
        self.original_inbounds = dict(main.INBOUNDS)
        self.original_subs = dict(main.SUBS)
        self.original_webproxy_assignments = dict(main.WEBPROXY_ASSIGNMENTS)
        self.original_webproxy_runtime_dirty = main.WEBPROXY_RUNTIME_DIRTY
        self.original_manager = main.XRAY_MANAGER
        self.original_connections = dict(main.connections)

        main.LINKS.clear()
        main.INBOUNDS.clear()
        main.connections.clear()
        main.SUBS.clear()
        main.WEBPROXY_ASSIGNMENTS.clear()
        main.WEBPROXY_RUNTIME_DIRTY = False
        main.XRAY_MANAGER = None
        ensure_builtin_inbounds(main.INBOUNDS, main.LINKS)
        main.ensure_telegram_webproxy_inbound(main.INBOUNDS)

        self.save_patch = patch("main.save_state", new=AsyncMock())
        self.sync_patch = patch("main._sync_xray_link", new=AsyncMock())
        self.activity_patch = patch("main.log_activity")
        self.save_patch.start()
        self.sync_patch.start()
        self.activity_patch.start()

    def tearDown(self):
        self.save_patch.stop()
        self.sync_patch.stop()
        self.activity_patch.stop()

        main.LINKS.clear()
        main.LINKS.update(self.original_links)
        main.INBOUNDS.clear()
        main.INBOUNDS.update(self.original_inbounds)
        main.SUBS.clear()
        main.SUBS.update(self.original_subs)
        main.WEBPROXY_ASSIGNMENTS.clear()
        main.WEBPROXY_ASSIGNMENTS.update(self.original_webproxy_assignments)
        main.WEBPROXY_RUNTIME_DIRTY = self.original_webproxy_runtime_dirty
        main.XRAY_MANAGER = self.original_manager
        main.connections.clear()
        main.connections.update(self.original_connections)


    async def test_telegram_webproxy_is_fifth_system_inbound_not_an_xray_profile(self):
        main.INBOUNDS.pop(main.WEBPROXY_INBOUND_ID, None)
        changed = main.ensure_telegram_webproxy_inbound(main.INBOUNDS)
        self.assertTrue(changed)
        self.assertFalse(main.ensure_telegram_webproxy_inbound(main.INBOUNDS))
        inbound = main.INBOUNDS[main.WEBPROXY_INBOUND_ID]
        self.assertEqual(inbound["protocol"], "telegram-webproxy")
        self.assertEqual(inbound["runtime_mode"], "telegram-tproxy-server")
        self.assertTrue(inbound["readonly"])
        self.assertTrue(inbound["managed_by_system"])
        self.assertNotIn(main.WEBPROXY_INBOUND_ID, BUILTIN_INBOUND_IDS)
        self.assertEqual(
            {item["protocol"] for item in main.INBOUNDS.values() if item.get("id") in BUILTIN_INBOUND_IDS},
            {"vless-ws", "vmess-ws", "trojan-ws", "shadowsocks-ws"},
        )

    async def test_user_webproxy_assignment_returns_a_separate_personal_telegram_link(self):
        created = await main.create_user(make_request({
            "inbound_ids": ["builtin-vless-ws"],
            "email": "WEB Proxy assigned user",
        }))
        user_id = created["user_id"]
        with (
            patch("main.webproxy_runtime_configured", return_value=True),
            patch("main.webproxy_runtime_ready", new=AsyncMock(return_value=True)),
            patch("main.webproxy_public_hostname", return_value="webproxy.example.test"),
            patch("main.sync_webproxy_profile_file", new=AsyncMock(return_value=True)) as sync_profiles,
        ):
            await main._set_user_webproxy_assignment(user_id, True)
            response = await main.get_user_webproxy(user_id, None)

        self.assertEqual(response["protocol"], "Telegram Web Proxy")
        self.assertEqual(response["transport"], "TLS + WebSocket")
        self.assertEqual(response["domain"], "webproxy.example.test")
        self.assertEqual(response["public_port"], 443)
        self.assertEqual(response["bridge_url"], "https://webproxy.example.test/")
        parsed = urlsplit(response["link"])
        self.assertEqual(parsed.scheme, "https")
        self.assertEqual(parsed.netloc, "t.me")
        self.assertEqual(parsed.path, "/webproxy")
        query = parse_qs(parsed.query)
        self.assertEqual(query["server"], ["webproxy.example.test"])
        assigned_secret = main.WEBPROXY_ASSIGNMENTS[user_id]["secret"]
        self.assertRegex(assigned_secret, r"^[0-9a-f]{32}$")
        self.assertEqual(query["secret"], [assigned_secret])
        sync_profiles.assert_awaited_once_with(reload_runtime=True)

        users = await main.list_users(make_request(method="GET"))
        self.assertTrue(all(profile["webproxy_assigned"] for profile in users["users"]))

        await main._set_user_webproxy_assignment(user_id, False)
        self.assertNotIn(user_id, main.WEBPROXY_ASSIGNMENTS)
        sync_profiles.assert_awaited_with(reload_runtime=True)

    async def test_webproxy_assignment_rolls_back_on_reload_failure_and_can_be_retried(self):
        created = await main.create_user(make_request({
            "inbound_ids": ["builtin-vless-ws"],
            "email": "WEB Proxy rollback user",
        }))
        user_id = created["user_id"]

        with (
            patch("main.webproxy_runtime_configured", return_value=True),
            patch("main.webproxy_runtime_ready", new=AsyncMock(return_value=True)),
            patch(
                "main.sync_webproxy_profile_file",
                new=AsyncMock(side_effect=[RuntimeError("simulated relay reload failure"), None, None]),
            ) as sync_profiles,
        ):
            with self.assertRaises(HTTPException) as failed:
                await main._set_user_webproxy_assignment(user_id, True)
            self.assertEqual(failed.exception.status_code, 503)
            self.assertNotIn(user_id, main.WEBPROXY_ASSIGNMENTS)
            self.assertEqual(sync_profiles.await_count, 2)

            # A subsequent save must create a fresh assignment instead of
            # silently treating the failed first save as already complete.
            await main._set_user_webproxy_assignment(user_id, True)

        self.assertIn(user_id, main.WEBPROXY_ASSIGNMENTS)

    async def test_webproxy_removal_restores_existing_assignment_after_reload_failure(self):
        created = await main.create_user(make_request({
            "inbound_ids": ["builtin-vless-ws"],
            "email": "WEB Proxy removal rollback user",
        }))
        user_id = created["user_id"]
        original = {
            "secret": "0123456789abcdef0123456789abcdef",
            "label": "Existing user",
            "assigned_at": "2026-12-27T12:00:00+00:00",
        }
        main.WEBPROXY_ASSIGNMENTS[user_id] = dict(original)

        with (
            patch("main.webproxy_runtime_configured", return_value=True),
            patch(
                "main.sync_webproxy_profile_file",
                new=AsyncMock(side_effect=[RuntimeError("simulated relay reload failure"), None]),
            ) as sync_profiles,
        ):
            with self.assertRaises(HTTPException):
                await main._set_user_webproxy_assignment(user_id, False)

        self.assertEqual(main.WEBPROXY_ASSIGNMENTS[user_id], original)
        self.assertEqual(sync_profiles.await_count, 2)

    async def test_create_user_with_webproxy_is_one_operation_and_returns_assigned_user(self):
        with (
            patch("main.webproxy_runtime_configured", return_value=True),
            patch("main.webproxy_runtime_ready", new=AsyncMock(return_value=True)),
            patch("main.sync_webproxy_profile_file", new=AsyncMock(return_value=True)) as sync_profiles,
        ):
            created = await main.create_user(make_request({
                "inbound_ids": ["builtin-vless-ws", "builtin-vmess-ws"],
                "webproxy_enabled": True,
                "email": "Create with Telegram Web Proxy",
            }))

        user_id = created["user_id"]
        self.assertIn(user_id, main.WEBPROXY_ASSIGNMENTS)
        self.assertEqual(created["profile_count"], 2)
        self.assertEqual(
            {
                uid for uid, link in main.LINKS.items()
                if str(link.get("user_group_id") or uid) == user_id
            },
            {profile["uuid"] for profile in created["profiles"]},
        )
        sync_profiles.assert_awaited_once_with(reload_runtime=True)

    async def test_failed_create_with_webproxy_leaves_no_user_or_orphan_assignment(self):
        with (
            patch("main.webproxy_runtime_configured", return_value=True),
            patch("main.webproxy_runtime_ready", new=AsyncMock(return_value=True)),
            patch(
                "main.sync_webproxy_profile_file",
                new=AsyncMock(side_effect=[RuntimeError("simulated relay reload failure"), None]),
            ),
        ):
            with self.assertRaises(HTTPException) as failed:
                await main.create_user(make_request({
                    "inbound_ids": ["builtin-vless-ws"],
                    "webproxy_enabled": True,
                    "email": "Create must roll back completely",
                }))

        self.assertEqual(failed.exception.status_code, 503)
        self.assertFalse(main.WEBPROXY_ASSIGNMENTS)
        self.assertFalse(main.LINKS)

    async def test_update_user_accepts_webproxy_selection_in_the_same_patch(self):
        created = await main.create_user(make_request({
            "inbound_ids": ["builtin-vless-ws"],
            "email": "Edit with Telegram Web Proxy",
        }))
        user_id = created["user_id"]

        with (
            patch("main.webproxy_runtime_configured", return_value=True),
            patch("main.webproxy_runtime_ready", new=AsyncMock(return_value=True)),
            patch("main.sync_webproxy_profile_file", new=AsyncMock(return_value=True)) as sync_profiles,
        ):
            await main.update_user(
                user_id,
                make_request({"label": "Edited and assigned", "webproxy_enabled": True}, method="PATCH"),
                None,
            )

        self.assertIn(user_id, main.WEBPROXY_ASSIGNMENTS)
        self.assertTrue(all(
            link["label"] == "Edited and assigned"
            for uid, link in main.LINKS.items()
            if str(link.get("user_group_id") or uid) == user_id
        ))
        sync_profiles.assert_awaited_once_with(reload_runtime=True)

    async def test_failed_runtime_reload_is_retried_even_when_profiles_file_is_unchanged(self):
        original_data_dir = main.DATA_DIR
        try:
            with tempfile.TemporaryDirectory() as temporary:
                main.DATA_DIR = Path(temporary)
                with (
                    patch("main.webproxy_runtime_configured", return_value=True),
                    patch(
                        "main._request_webproxy_supervisor_reload_sync",
                        side_effect=RuntimeError("first reload fails"),
                    ) as reload_runtime,
                ):
                    with self.assertRaises(RuntimeError):
                        await main.sync_webproxy_profile_file(reload_runtime=True)
                    self.assertTrue(main.WEBPROXY_RUNTIME_DIRTY)
                    self.assertTrue(main._webproxy_profiles_path().exists())

                    # profiles.json already contains the desired JSON. The dirty
                    # flag must still make the next call send a real reload request.
                    reload_runtime.side_effect = None
                    await main.sync_webproxy_profile_file(reload_runtime=True)

                    self.assertEqual(reload_runtime.call_count, 2)
                    self.assertFalse(main.WEBPROXY_RUNTIME_DIRTY)
        finally:
            main.DATA_DIR = original_data_dir

    async def test_webproxy_link_generation_uses_hostname_and_secret_only(self):
        secret = "0123456789abcdef0123456789abcdef"
        link = main.build_webproxy_link("edge.example.test", secret)
        parsed = urlsplit(link)
        self.assertEqual((parsed.scheme, parsed.netloc, parsed.path), ("https", "t.me", "/webproxy"))
        self.assertEqual(parse_qs(parsed.query), {"server": ["edge.example.test"], "secret": [secret]})

    async def test_default_vip_user_is_renamed_and_has_all_four_inbounds(self):
        original_flag = main._default_link_created
        main._default_link_created = False
        try:
            await main.ensure_default_link()
            ensure_builtin_inbounds(main.INBOUNDS, main.LINKS)
            await main.ensure_default_user_profiles()

            defaults = [
                (uid, profile) for uid, profile in main.LINKS.items()
                if profile.get("is_default")
            ]
            self.assertEqual(len(defaults), 1)
            default_uid, _default_profile = defaults[0]
            group_id = str(main.LINKS[default_uid].get("user_group_id") or default_uid)
            profiles = {
                uid: profile for uid, profile in main.LINKS.items()
                if str(profile.get("user_group_id") or uid) == group_id
            }

            self.assertEqual(len(profiles), 4)
            self.assertEqual(
                {profile.get("inbound_id") for profile in profiles.values()},
                set(BUILTIN_INBOUND_IDS),
            )
            self.assertEqual(
                {profile.get("label") for profile in profiles.values()},
                {main.DEFAULT_USER_LABEL},
            )
            self.assertEqual(
                {profile.get("client_uuid") for profile in profiles.values()},
                {main.DEFAULT_USER_CLIENT_ID},
            )
            self.assertEqual(
                {
                    main._profile_client_credential(uid, profile)
                    for uid, profile in profiles.items()
                },
                {main.DEFAULT_USER_CLIENT_ID},
            )

            # Startup provisioning is idempotent and must not add duplicates.
            before = set(main.LINKS)
            await main.ensure_default_user_profiles()
            self.assertEqual(set(main.LINKS), before)
        finally:
            main._default_link_created = original_flag

    async def test_one_logical_user_can_own_all_four_inbounds(self):
        created = await main.create_user(make_request({
            "inbound_ids": ["builtin-vless-ws", "builtin-shadowsocks-ws"],
            "email": "Omid Multi",
            "limit_value": 5,
            "limit_unit": "GB",
            "expires_days": 30,
            "ip_limit": 2,
            "speed_limit_value": 12,
            "speed_limit_unit": "MBIT",
        }))

        user_id = created["user_id"]
        self.assertEqual(created["profile_count"], 2)
        self.assertEqual(len(created["profiles"]), 2)

        initial_schemes = {
            profile["protocol"]: urlsplit(profile["client_link"]).scheme
            for profile in created["profiles"]
        }
        self.assertEqual(initial_schemes["vless-ws"], "vless")
        self.assertEqual(initial_schemes["shadowsocks-ws"], "ss")

        added = await main.add_user_inbounds(
            user_id,
            make_request({"inbound_ids": ["builtin-vmess-ws", "builtin-trojan-ws"]}),
        )
        self.assertEqual(len(added["profiles"]), 2)

        users = await main.list_users(make_request(method="GET"))
        self.assertEqual(users["count"], 1)
        self.assertEqual(users["profiles_count"], 4)
        self.assertEqual(len(users["users"]), 4)

        grouped = users["users"]
        self.assertEqual({profile["user_id"] for profile in grouped}, {user_id})
        self.assertEqual(
            {profile["protocol"] for profile in grouped},
            {"vless-ws", "vmess-ws", "trojan-ws", "shadowsocks-ws"},
        )
        expected_schemes = {
            "vless-ws": "vless",
            "vmess-ws": "vmess",
            "trojan-ws": "trojan",
            "shadowsocks-ws": "ss",
        }
        for profile in grouped:
            self.assertEqual(urlsplit(profile["client_link"]).scheme, expected_schemes[profile["protocol"]])
            self.assertEqual(profile["user_group_id"], user_id)

        inbounds = await main.list_inbounds(make_request(method="GET"))
        self.assertEqual(
            {item["id"] for item in inbounds["inbounds"]},
            set(BUILTIN_INBOUND_IDS) | {main.WEBPROXY_INBOUND_ID},
        )
        webproxy = next(item for item in inbounds["inbounds"] if item["id"] == main.WEBPROXY_INBOUND_ID)
        self.assertEqual(webproxy["protocol"], "telegram-webproxy")
        self.assertEqual(webproxy["transport"], "TLS + WebSocket")
        self.assertEqual(webproxy["public_port"], 443)
        self.assertEqual(webproxy["internal_port"], 8080)
        self.assertEqual(webproxy["users_count"], 0)
        self.assertTrue(webproxy["readonly"])
        self.assertTrue(webproxy["managed_by_system"])
        xray_inbounds = [item for item in inbounds["inbounds"] if item["id"] in BUILTIN_INBOUND_IDS]
        for item in xray_inbounds:
            self.assertEqual(item["users_count"], 1)
            self.assertTrue(item["readonly"])
        self.assertTrue(all(not profile.get("webproxy_assigned") for profile in grouped))

    async def test_custom_client_uuid_is_shared_across_profiles_and_used_as_client_credential(self):
        raw_uuid = "A1B2C3D4E5F60718293A4B5C6D7E8F90"
        expected_uuid = "a1b2c3d4-e5f6-0718-293a-4b5c6d7e8f90"
        created = await main.create_user(make_request({
            "inbound_ids": list(BUILTIN_INBOUND_IDS),
            "email": "Custom UUID user",
            "client_uuid": raw_uuid,
        }))

        self.assertEqual(created["client_uuid"], expected_uuid)
        profiles = created["profiles"]
        self.assertEqual({profile["client_uuid"] for profile in profiles}, {expected_uuid})

        by_protocol = {profile["protocol"]: profile for profile in profiles}
        vless_profile = by_protocol["vless-ws"]
        vless_url = urlsplit(vless_profile["client_link"])
        self.assertEqual(vless_url.username, expected_uuid)
        self.assertEqual(
            parse_qs(vless_url.query)["path"][0],
            "/ws/" + vless_profile["uuid"],
        )

        vmess_profile = by_protocol["vmess-ws"]
        vmess_payload = vmess_profile["client_link"].split("://", 1)[1]
        vmess_data = json.loads(base64.b64decode(vmess_payload).decode("utf-8"))
        self.assertEqual(vmess_data["id"], vmess_profile["uuid"])
        self.assertNotEqual(vmess_data["id"], expected_uuid)
        self.assertEqual(vmess_data["path"], "/vmess/" + vmess_profile["uuid"])

        trojan_profile = by_protocol["trojan-ws"]
        trojan_url = urlsplit(trojan_profile["client_link"])
        self.assertEqual(trojan_url.username, expected_uuid)
        self.assertEqual(parse_qs(trojan_url.query)["path"][0], "/trojan/" + trojan_profile["uuid"])
        self.assertEqual(main.LINKS[trojan_profile["uuid"]]["password"], expected_uuid)

        ss_profile = by_protocol["shadowsocks-ws"]
        ss_url = urlsplit(ss_profile["client_link"])
        ss_payload = ss_url.netloc.split("@", 1)[0]
        ss_payload += "=" * (-len(ss_payload) % 4)
        self.assertEqual(base64.b64decode(ss_payload).decode("utf-8"), "aes-256-gcm:" + expected_uuid)
        ss_plugin = parse_qs(ss_url.query)["plugin"][0]
        self.assertIn("path=/ws/shadowsocks/" + ss_profile["uuid"], ss_plugin)
        self.assertEqual(main.LINKS[ss_profile["uuid"]]["ss_password"], expected_uuid)


    async def test_client_uuid_is_auto_generated_when_empty_and_validated_when_supplied(self):
        created = await main.create_user(make_request({
            "inbound_ids": ["builtin-vless-ws", "builtin-vmess-ws"],
            "email": "Auto UUID user",
            "client_uuid": "",
        }))
        generated = created["client_uuid"]
        self.assertRegex(generated, r"^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$")
        self.assertEqual({profile["client_uuid"] for profile in created["profiles"]}, {generated})
        added = await main.add_user_inbounds(
            created["user_id"],
            make_request({"inbound_ids": ["builtin-trojan-ws", "builtin-shadowsocks-ws"]}),
        )
        self.assertEqual({profile["client_uuid"] for profile in added["profiles"]}, {generated})

        with self.assertRaises(HTTPException) as invalid:
            await main.create_user(make_request({
                "inbound_ids": ["builtin-vless-ws"],
                "email": "Invalid UUID user",
                "client_uuid": "ThisCustomIdIsLongerThanThirtyBytes",
            }))
        self.assertEqual(invalid.exception.status_code, 400)

    async def test_xray_custom_text_id_is_preserved_and_can_be_changed_in_edit_user(self):
        custom_id = "Telegram-ID-IRAN5090"
        created = await main.create_user(make_request({
            "inbound_ids": list(BUILTIN_INBOUND_IDS),
            "email": "Custom text ID",
            "client_uuid": custom_id,
        }))
        user_id = created["user_id"]
        self.assertEqual(created["client_uuid"], custom_id)
        self.assertEqual({p["client_uuid"] for p in created["profiles"]}, {custom_id})

        by_protocol = {p["protocol"]: p for p in created["profiles"]}
        vless_profile = by_protocol["vless-ws"]
        self.assertEqual(urlsplit(vless_profile["client_link"]).username, custom_id)
        vmess_payload = by_protocol["vmess-ws"]["client_link"].split("://", 1)[1]
        vmess_data = json.loads(base64.b64decode(vmess_payload).decode("utf-8"))
        self.assertEqual(vmess_data["id"], by_protocol["vmess-ws"]["uuid"])
        self.assertNotEqual(vmess_data["id"], custom_id)
        self.assertEqual(main.XRAY_MANAGER, None)

        changed_id = "OMID-EDIT-5090"
        await main.update_user(user_id, make_request({"client_uuid": changed_id}, method="PATCH"), None)
        updated_profiles = [
            p for p in main.LINKS.values()
            if str(p.get("user_group_id") or "") == user_id
        ]
        self.assertEqual({p["client_uuid"] for p in updated_profiles}, {changed_id})
        self.assertEqual(main.LINKS[by_protocol["trojan-ws"]["uuid"]]["password"], changed_id)
        self.assertEqual(main.LINKS[by_protocol["shadowsocks-ws"]["uuid"]]["ss_password"], changed_id)
        self.assertEqual(urlsplit(main._profile_view(
            by_protocol["vless-ws"]["uuid"],
            main.LINKS[by_protocol["vless-ws"]["uuid"]],
            main.INBOUNDS["builtin-vless-ws"],
            "staging.example.test",
            "https",
        )["client_link"]).username, changed_id)

    async def test_client_id_edit_rejects_duplicate_and_blank_generates_new_id(self):
        first = await main.create_user(make_request({
            "inbound_ids": ["builtin-vless-ws"],
            "email": "First custom ID",
            "client_uuid": "First-ID-5090",
        }))
        second = await main.create_user(make_request({
            "inbound_ids": ["builtin-vless-ws"],
            "email": "Second custom ID",
            "client_uuid": "Second-ID-5090",
        }))
        with self.assertRaises(HTTPException) as duplicate:
            await main.update_user(
                second["user_id"],
                make_request({"client_uuid": "First-ID-5090"}, method="PATCH"),
                None,
            )
        self.assertEqual(duplicate.exception.status_code, 409)
        await main.update_user(second["user_id"], make_request({"client_uuid": ""}, method="PATCH"), None)
        new_id = next(
            p["client_uuid"] for p in main.LINKS.values()
            if str(p.get("user_group_id") or "") == second["user_id"]
        )
        self.assertRegex(new_id, r"^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$")

    async def test_client_uuid_must_be_unique_within_each_inbound(self):
        shared_uuid = "123456781234123412341234567890ab"
        first = await main.create_user(make_request({
            "inbound_ids": ["builtin-vless-ws"],
            "email": "First UUID",
            "client_uuid": shared_uuid,
        }))
        # The same client UUID is valid in a different Inbound.
        second = await main.create_user(make_request({
            "inbound_ids": ["builtin-vmess-ws"],
            "email": "Second UUID",
            "client_uuid": shared_uuid,
        }))
        self.assertEqual(first["client_uuid"], second["client_uuid"])

        with self.assertRaises(HTTPException) as duplicate:
            await main.create_user(make_request({
                "inbound_ids": ["builtin-vless-ws"],
                "email": "Duplicate UUID",
                "client_uuid": shared_uuid,
            }))
        self.assertEqual(duplicate.exception.status_code, 409)

    async def test_shared_user_settings_propagate_to_all_profiles(self):
        created = await main.create_user(make_request({
            "inbound_ids": list(BUILTIN_INBOUND_IDS),
            "email": "Before edit",
            "client_uuid": "Before-ID-5090",
            "limit_value": 2,
            "limit_unit": "GB",
            "expires_days": 14,
        }))
        user_id = created["user_id"]
        first_profile_id = created["profiles"][0]["uuid"]
        for profile in created["profiles"]:
            main.LINKS[profile["uuid"]]["used_bytes"] = 1234
            main.LINKS[profile["uuid"]]["up_bytes"] = 500
            main.LINKS[profile["uuid"]]["down_bytes"] = 734

        await main.update_link(first_profile_id, make_request({
            "label": "After edit",
            "client_uuid": "After-ID-5090",
            "note": "shared note",
            "limit_value": 7,
            "limit_unit": "GB",
            "expires_days": 45,
            "ip_limit": 3,
            "speed_limit_value": 9,
            "speed_limit_unit": "MBIT",
            "sub_token": "OMID-UPDATED",
            "active": False,
            "reset_usage": True,
        }))

        grouped = [
            link for link in main.LINKS.values()
            if str(link.get("user_group_id") or "") == user_id
        ]
        self.assertEqual(len(grouped), 4)
        self.assertEqual({link["label"] for link in grouped}, {"After edit"})
        self.assertEqual({link["client_uuid"] for link in grouped}, {"After-ID-5090"})
        self.assertEqual({link["sub_token"] for link in grouped}, {"OMID-UPDATED"})
        self.assertEqual({link["note"] for link in grouped}, {"shared note"})
        self.assertEqual({link["limit_bytes"] for link in grouped}, {7 * 1024 ** 3})
        self.assertEqual({link["ip_limit"] for link in grouped}, {3})
        self.assertEqual(len({link["expires_at"] for link in grouped}), 1)
        self.assertEqual(len({link["speed_limit_bytes"] for link in grouped}), 1)
        self.assertGreater(grouped[0]["speed_limit_bytes"], 0)
        self.assertEqual({link["active"] for link in grouped}, {False})
        self.assertEqual({link["used_bytes"] for link in grouped}, {0})
        self.assertEqual({link["up_bytes"] for link in grouped}, {0})
        self.assertEqual({link["down_bytes"] for link in grouped}, {0})

    async def test_legacy_stats_tag_input_is_ignored_for_new_users(self):
        created = await main.create_user(make_request({
            "inbound_ids": ["builtin-vless-ws"],
            "email": "No stats tag",
            "custom_uid": "telegram-100-iran5090",
        }))
        self.assertEqual(created["profiles"][0].get("custom_uid", ""), "")

    async def test_shared_user_subscription_has_metadata_socks5_then_named_inbound_links(self):
        created = await main.create_user(make_request({
            "inbound_ids": list(BUILTIN_INBOUND_IDS),
            "email": "Subscription user",
            "client_uuid": "Subscription-ID-5090",
            "sub_token": "OMID-MULTI",
            "limit_value": 1,
            "limit_unit": "GB",
        }))
        profiles = created["profiles"]
        self.assertEqual({profile["sub_token"] for profile in profiles}, {"OMID-MULTI"})
        self.assertEqual(len({profile["sub_url"] for profile in profiles}), 1)
        for profile, used in zip(profiles, (10, 20, 30, 40)):
            main.LINKS[profile["uuid"]]["used_bytes"] = used

        response = await main.subscription_single("OMID-MULTI", make_request(method="GET"))
        body = base64.b64decode(response.body).decode()
        lines = [line for line in body.splitlines() if line.strip()]
        self.assertEqual(len(lines), 5)
        self.assertTrue(lines[0].startswith("socks5://127.0.0.1:1080#"))
        metadata = unquote(urlsplit(lines[0]).fragment)
        self.assertTrue(metadata.startswith("Subscription user | 📊"))
        self.assertFalse(metadata.startswith("Username: "))
        self.assertNotIn("Subscription-ID-5090", metadata)
        self.assertIn("📊", metadata)
        self.assertIn("📊100 B/1.00 GB", metadata)
        self.assertIn("⏳∞D", metadata)
        self.assertNotIn("t.me/webproxy", body)

        config_lines = lines[1:]
        self.assertEqual(
            {line.split("://", 1)[0] for line in config_lines},
            {"vless", "vmess", "trojan", "ss"},
        )

        remarks = []
        for line in config_lines:
            scheme, payload = line.split("://", 1)
            if scheme == "vmess":
                vmess_raw = base64.b64decode(payload).decode("utf-8")
                remarks.append(json.loads(vmess_raw)["ps"])
            else:
                remarks.append(unquote(urlsplit(line).fragment))

        self.assertEqual(
            remarks,
            [
                "VLESS · WebSocket",
                "VMess · WebSocket",
                "Trojan · WebSocket",
                "Shadowsocks · WebSocket",
            ],
        )
        self.assertTrue(all("📊" not in remark for remark in remarks))
        self.assertTrue(all("Subscription user" not in remark for remark in remarks))

    def test_socks5_status_link_uses_user_username_instead_of_client_id(self):
        from datetime import datetime, timedelta

        profile = {
            "label": "Username Example",
            "client_uuid": "Telegram-ID-IRAN5090",
            "used_bytes": 256,
            "limit_bytes": 1024,
            "expires_at": (datetime.now() + timedelta(days=2)).isoformat(),
        }
        link = main.build_socks5_status_link(profile)
        self.assertTrue(link.startswith("socks5://127.0.0.1:1080#"))
        remark = unquote(urlsplit(link).fragment)
        self.assertEqual(
            remark,
            "Username Example | 📊256 B/1.0 KB | ⏳2D",
        )
        self.assertNotIn("Telegram-ID-IRAN5090", remark)

        unlimited_profile = {
            "label": "Unlimited User",
            "used_bytes": 0,
            "limit_bytes": 0,
        }
        unlimited_remark = unquote(
            urlsplit(main.build_socks5_status_link(unlimited_profile)).fragment
        )
        self.assertTrue(
            unlimited_remark.startswith("Unlimited User | 📊0 B/UNLIMITED |")
        )

    async def test_subscription_metadata_is_added_once_per_logical_user(self):
        first = await main.create_user(make_request({
            "inbound_ids": ["builtin-vless-ws"],
            "email": "First subscription user",
            "client_uuid": "First-ID-5090",
        }))
        second = await main.create_user(make_request({
            "inbound_ids": ["builtin-vmess-ws"],
            "email": "Second subscription user",
            "client_uuid": "Second-ID-5090",
        }))
        profiles = [
            (profile["uuid"], main.LINKS[profile["uuid"]])
            for created in (first, second)
            for profile in created["profiles"]
        ]
        lines = main.subscription_link_lines(profiles, "staging.example.test")
        metadata = [line for line in lines if line.startswith("socks5://")]
        configs = [line for line in lines if not line.startswith("socks5://")]
        self.assertEqual(len(metadata), 2)
        self.assertEqual(len(configs), 2)
        first_remark = unquote(urlsplit(metadata[0]).fragment)
        second_remark = unquote(urlsplit(metadata[1]).fragment)
        self.assertTrue(first_remark.startswith("First subscription user | 📊"))
        self.assertTrue(second_remark.startswith("Second subscription user | 📊"))
        self.assertFalse(first_remark.startswith("Username: "))
        self.assertFalse(second_remark.startswith("Username: "))
        self.assertNotIn("First-ID-5090", first_remark)
        self.assertNotIn("Second-ID-5090", second_remark)

    def test_build_vless_remark_uses_user_name_without_omid_prefix(self):
        link = {
            "label": "𝛰𝑀𝐼𝐷 𝐼𝑅𝐴𝑁 𝑉𝐼𝑃",
            "used_bytes": 2048,
            "limit_bytes": 0,
            "expires_at": None,
        }
        self.assertEqual(
            main.build_vless_remark(link),
            "𝛰𝑀𝐼𝐷 𝐼𝑅𝐴𝑁 𝑉𝐼𝑃 | 📊2.0 KB/UNLIMITED | ⏳∞D",
        )
        self.assertEqual(
            main.build_vless_remark(link, include_usage=False),
            "𝛰𝑀𝐼𝐷 𝐼𝑅𝐴𝑁 𝑉𝐼𝑃",
        )

    async def test_subscription_without_custom_token_uses_logical_user_id(self):
        created = await main.create_user(make_request({
            "inbound_ids": ["builtin-vmess-ws", "builtin-trojan-ws"],
            "email": "No token user",
        }))
        user_id = created["user_id"]
        self.assertTrue(all(profile["sub_url"].endswith("/sub/" + user_id) for profile in created["profiles"]))
        response = await main.subscription_single(user_id, make_request(method="GET"))
        import base64
        body = base64.b64decode(response.body).decode()
        lines = [line for line in body.splitlines() if line.strip()]
        self.assertEqual(len(lines), 3)
        self.assertTrue(lines[0].startswith("socks5://127.0.0.1:1080#"))
        self.assertNotIn("t.me/webproxy", body)
        self.assertTrue(any(line.startswith("vmess://") for line in lines))
        self.assertTrue(any(line.startswith("trojan://") for line in lines))
        protocol_remarks = []
        for line in lines[1:]:
            scheme, payload = line.split("://", 1)
            if scheme == "vmess":
                vmess_raw = base64.b64decode(payload).decode("utf-8")
                protocol_remarks.append(json.loads(vmess_raw)["ps"])
            else:
                protocol_remarks.append(unquote(urlsplit(line).fragment))
        self.assertEqual(
            protocol_remarks,
            ["VMess · WebSocket", "Trojan · WebSocket"],
        )

    async def test_shared_user_public_page_uses_original_branded_subscription_ui(self):
        await main.create_user(make_request({
            "inbound_ids": ["builtin-vless-ws", "builtin-shadowsocks-ws"],
            "email": "Branded subscription user",
            "sub_token": "OMID-PUBLIC",
            "limit_value": 1,
            "limit_unit": "GB",
        }))
        browser = make_request(method="GET")
        browser.scope["headers"].extend([
            (b"user-agent", b"Mozilla/5.0 Chrome/120.0"),
            (b"accept", b"text/html,application/xhtml+xml"),
        ])

        response = await main.subscription_single("OMID-PUBLIC", browser)
        html = response.body.decode("utf-8")
        self.assertIn('class="sub-card" id="root"', html)
        self.assertIn("usage-hero", html)
        self.assertIn('const UUID = "OMID-PUBLIC";', html)
        self.assertIn('/api/public/one/"+UUID', html)
        self.assertIn("function showProfileQR(index)", html)
        self.assertIn('id="tab-configs"', html)

    async def test_shared_user_public_data_uses_aggregate_quota_and_all_profiles(self):
        created = await main.create_user(make_request({
            "inbound_ids": ["builtin-vless-ws", "builtin-shadowsocks-ws"],
            "email": "Public data user",
            "sub_token": "OMID-DATA",
            "limit_value": 1,
            "limit_unit": "GB",
        }))
        first_id, second_id = [profile["uuid"] for profile in created["profiles"]]
        main.LINKS[first_id]["used_bytes"] = 120 * 1024 ** 2
        main.LINKS[second_id]["used_bytes"] = 80 * 1024 ** 2

        data = await main.public_sub_data("OMID-DATA", make_request(method="GET"))
        self.assertTrue(data["shared_user"])
        self.assertEqual(data["name"], "Public data user")
        self.assertEqual(data["used_bytes"], 200 * 1024 ** 2)
        self.assertEqual(data["limit_bytes"], 1024 ** 3)
        self.assertEqual(len(data["links"]), 2)
        self.assertEqual({link["uuid"] for link in data["links"]}, {first_id, second_id})
        self.assertTrue(data["sub_url"].endswith("/sub/OMID-DATA"))

    async def test_public_subscription_url_keeps_localhost_port(self):
        request = make_request({
            "inbound_ids": ["builtin-vless-ws"],
            "email": "Local preview user",
            "sub_token": "OMID-LOCAL",
        })
        request.scope["scheme"] = "http"
        request.scope["server"] = ("127.0.0.1", 8000)
        request.scope["headers"] = [
            (key, b"127.0.0.1:8000" if key == b"host" else value)
            for key, value in request.scope["headers"]
        ]

        created = await main.create_user(request)
        self.assertIn("http://127.0.0.1:8000/sub/OMID-LOCAL", created["sub_url"])

        links_payload = await main.list_links(request)
        self.assertIn("http://127.0.0.1:8000/sub/OMID-LOCAL", links_payload["links"][0]["sub_url"])

        public_data = await main.public_sub_data("OMID-LOCAL", request)
        self.assertIn("http://127.0.0.1:8000/sub/OMID-LOCAL", public_data["sub_url"])

    async def test_single_subscription_details_api_returns_all_user_profiles_and_shared_quota(self):
        created = await main.create_user(make_request({
            "inbound_ids": ["builtin-vless-ws", "builtin-shadowsocks-ws"],
            "email": "Single page user",
            "sub_token": "OMID-ONE",
            "limit_value": 1,
            "limit_unit": "GB",
        }))
        first_id, second_id = [profile["uuid"] for profile in created["profiles"]]
        main.LINKS[first_id]["used_bytes"] = 150 * 1024 ** 2
        main.LINKS[first_id]["up_bytes"] = 50 * 1024 ** 2
        main.LINKS[first_id]["down_bytes"] = 100 * 1024 ** 2
        main.LINKS[second_id]["used_bytes"] = 250 * 1024 ** 2
        main.LINKS[second_id]["up_bytes"] = 75 * 1024 ** 2
        main.LINKS[second_id]["down_bytes"] = 175 * 1024 ** 2

        data = await main.public_single_data("OMID-ONE", make_request(method="GET"))
        self.assertTrue(data["shared_user"])
        self.assertEqual(data["label"], "Single page user")
        self.assertEqual(data["used_bytes"], 400 * 1024 ** 2)
        self.assertEqual(data["limit_bytes"], 1024 ** 3)
        self.assertEqual(data["up_bytes"], 125 * 1024 ** 2)
        self.assertEqual(data["down_bytes"], 275 * 1024 ** 2)
        self.assertEqual(len(data["profiles"]), 2)
        self.assertEqual({profile["uuid"] for profile in data["profiles"]}, {first_id, second_id})
        self.assertTrue(data["sub_url"].endswith("/sub/OMID-ONE"))

    async def test_user_quota_and_ip_limit_are_aggregated_across_profiles(self):
        created = await main.create_user(make_request({
            "inbound_ids": ["builtin-vless-ws", "builtin-shadowsocks-ws"],
            "email": "Shared limits",
            "limit_value": 1,
            "limit_unit": "GB",
            "ip_limit": 1,
        }))
        profiles = created["profiles"]
        first_id, second_id = profiles[0]["uuid"], profiles[1]["uuid"]
        main.LINKS[first_id]["used_bytes"] = 700 * 1024 ** 2
        main.LINKS[second_id]["used_bytes"] = 200 * 1024 ** 2
        self.assertEqual(main.logical_user_used_bytes(main.LINKS[first_id]), 900 * 1024 ** 2)
        self.assertTrue(main.is_link_allowed(main.LINKS[first_id]))
        self.assertTrue(main.is_link_allowed(main.LINKS[second_id]))

        main.connections.clear()
        main.connections["session-one"] = {"uuid": first_id, "ip": "198.51.100.10"}
        self.assertFalse(main.is_ip_allowed(main.LINKS[second_id], second_id, "198.51.100.20"))
        self.assertTrue(main.is_ip_allowed(main.LINKS[second_id], second_id, "198.51.100.10"))

        main.LINKS[second_id]["used_bytes"] = 400 * 1024 ** 2
        self.assertEqual(main.logical_user_used_bytes(main.LINKS[first_id]), 1100 * 1024 ** 2)
        self.assertFalse(main.is_link_allowed(main.LINKS[first_id]))

    async def test_fixed_inbounds_cannot_be_created_edited_or_deleted(self):
        with self.assertRaises(HTTPException) as create_error:
            await main.create_inbound(make_request({
                "remark": "Unauthorized extra",
                "protocol": "vless-ws",
                "port": 443,
            }))
        self.assertEqual(create_error.exception.status_code, 403)

        with self.assertRaises(HTTPException) as update_error:
            await main.update_inbound(BUILTIN_INBOUND_IDS[0], make_request({"remark": "Changed"}))
        self.assertEqual(update_error.exception.status_code, 403)

        with self.assertRaises(HTTPException) as delete_error:
            await main.delete_inbound(BUILTIN_INBOUND_IDS[0])
        self.assertEqual(delete_error.exception.status_code, 403)

    async def test_fixed_inbound_settings_cannot_be_changed_through_legacy_user_api(self):
        created = await main.create_user(make_request({
            "inbound_ids": ["builtin-shadowsocks-ws"],
            "email": "Immutable Shadowsocks",
        }))
        profile_id = created["profiles"][0]["uuid"]
        for field, value in (
            ("protocol", "vless-ws"),
            ("port", 8443),
            ("fingerprint", "firefox"),
            ("alpn", "h2"),
        ):
            with self.subTest(field=field):
                with self.assertRaises(HTTPException) as blocked:
                    await main.update_link(profile_id, make_request({field: value}))
                self.assertEqual(blocked.exception.status_code, 403)

        profile = main.LINKS[profile_id]
        self.assertEqual(profile["protocol"], "shadowsocks-ws")
        self.assertEqual(profile["port"], 443)
        self.assertEqual(profile["fingerprint"], "chrome")

    async def test_user_cannot_remove_the_final_inbound_profile(self):
        created = await main.create_user(make_request({
            "inbound_ids": ["builtin-vless-ws"],
            "email": "Keep one",
        }))
        user_id = created["user_id"]
        profile_id = created["profiles"][0]["uuid"]

        with self.assertRaises(HTTPException) as remove_error:
            await main.remove_user_inbound(user_id, "builtin-vless-ws")
        self.assertEqual(remove_error.exception.status_code, 409)

        with self.assertRaises(HTTPException) as legacy_delete_error:
            await main.delete_link(profile_id)
        self.assertEqual(legacy_delete_error.exception.status_code, 409)
        self.assertIn(profile_id, main.LINKS)

    async def test_user_can_remove_one_of_multiple_profiles_but_keep_the_rest(self):
        created = await main.create_user(make_request({
            "inbound_ids": ["builtin-vless-ws", "builtin-shadowsocks-ws"],
            "email": "Multiple",
        }))
        user_id = created["user_id"]
        removed = await main.remove_user_inbound(user_id, "builtin-shadowsocks-ws")
        self.assertEqual(removed["removed_inbound"], "builtin-shadowsocks-ws")
        remaining = [
            profile for profile in main.LINKS.values()
            if str(profile.get("user_group_id") or "") == user_id
        ]
        self.assertEqual(len(remaining), 1)
        self.assertEqual(remaining[0]["protocol"], "vless-ws")

    async def test_invalid_or_duplicate_inbound_selection_is_rejected(self):
        with self.assertRaises(HTTPException) as invalid:
            await main.create_user(make_request({"inbound_ids": ["not-a-built-in"]}))
        self.assertEqual(invalid.exception.status_code, 400)

        created = await main.create_user(make_request({
            "inbound_ids": ["builtin-vless-ws"],
            "email": "Single",
        }))
        with self.assertRaises(HTTPException) as duplicate:
            await main.add_user_inbounds(
                created["user_id"],
                make_request({"inbound_ids": ["builtin-vless-ws"]}),
            )
        self.assertEqual(duplicate.exception.status_code, 409)


if __name__ == "__main__":
    unittest.main()
