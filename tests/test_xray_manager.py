import unittest
from datetime import datetime, timedelta
from unittest.mock import AsyncMock

from inbound_registry import legacy_inbound_id
from xray_manager import XrayManager


def inbound(inbound_id, protocol, *, source="panel", runtime_mode="xray-core", enabled=True):
    family = protocol.split("-", 1)[0]
    return {
        "id": inbound_id,
        "remark": f"{family} test",
        "protocol": protocol,
        "family": family,
        "transport": "ws",
        "security": "tls",
        "port": 443,
        "enabled": enabled,
        "source": source,
        "runtime_mode": runtime_mode,
    }


def user(uid, protocol, inbound_id=None, **extra):
    result = {
        "protocol": protocol,
        "active": True,
        "limit_bytes": 0,
        "used_bytes": 0,
        "expires_at": None,
    }
    if inbound_id:
        result["inbound_id"] = inbound_id
    result.update(extra)
    return result


class XrayManagerTests(unittest.TestCase):
    def setUp(self):
        self.manager = XrayManager()

    def test_all_supported_websocket_families_are_eligible(self):
        for protocol in ("vless-ws", "vmess-ws", "trojan-ws", "shadowsocks-ws"):
            with self.subTest(protocol=protocol):
                self.assertTrue(self.manager._eligible("id-1", user("id-1", protocol)))

    def test_legacy_stats_tag_no_longer_overrides_xray_identity(self):
        for family, protocol in (
            ("vless", "vless-ws"),
            ("vmess", "vmess-ws"),
            ("trojan", "trojan-ws"),
            ("shadowsocks", "shadowsocks-ws"),
        ):
            with self.subTest(family=family):
                profile = user(
                    "profile-uuid",
                    protocol,
                    "builtin-" + protocol,
                    custom_uid="legacy-unused-stats-tag",
                    password="trojan-secret",
                    ss_password="shadowsocks-secret",
                    ss_method="aes-256-gcm",
                )
                xray_user = self.manager._xray_user("profile-uuid", profile, family)
                self.assertEqual(xray_user["email"], "omid-profile-uuid")

        legacy = self.manager._xray_user("legacy-profile", user("legacy-profile", "vless-ws"), "vless")
        self.assertEqual(legacy["email"], "omid-legacy-profile")

    def test_custom_client_uuid_is_used_for_native_xray_credentials(self):
        client_uuid = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
        expected = {
            "vless": {"id": client_uuid},
            "vmess": {"id": "internal-profile-id"},
            "trojan": {"password": client_uuid},
            "shadowsocks": {"password": client_uuid},
        }
        protocols = {
            "vless": "vless-ws",
            "vmess": "vmess-ws",
            "trojan": "trojan-ws",
            "shadowsocks": "shadowsocks-ws",
        }
        for family, protocol in protocols.items():
            with self.subTest(family=family):
                profile = user(
                    "internal-profile-id",
                    protocol,
                    "builtin-" + protocol,
                    client_uuid=client_uuid,
                    password=client_uuid,
                    ss_password=client_uuid,
                )
                xray_user = self.manager._xray_user("internal-profile-id", profile, family)
                for key, value in expected[family].items():
                    self.assertEqual(xray_user[key], value)

    def test_vmess_uses_internal_profile_uuid_not_custom_client_id(self):
        profile_id = "12345678-1234-4234-8234-123456789abc"
        profile = user(
            profile_id, "vmess-ws", "builtin-vmess-ws",
            client_uuid="Telegram-ID-IRAN5090",
        )
        self.assertEqual(
            self.manager._xray_user(profile_id, profile, "vmess")["id"],
            profile_id,
        )

    def test_credential_signature_changes_when_client_id_changes(self):
        profile_id = "12345678-1234-4234-8234-123456789abc"
        before = user(profile_id, "vless-ws", "builtin-vless-ws", client_uuid="old-client-id")
        after = dict(before, client_uuid="new-client-id")
        self.assertNotEqual(
            self.manager._credential_signature(profile_id, before, "vless"),
            self.manager._credential_signature(profile_id, after, "vless"),
        )

    def test_vmess_signature_ignores_editable_client_id(self):
        profile_id = "12345678-1234-4234-8234-123456789abc"
        before = user(profile_id, "vmess-ws", "builtin-vmess-ws", client_uuid="old-client-id")
        after = dict(before, client_uuid="new-client-id")
        self.assertEqual(
            self.manager._credential_signature(profile_id, before, "vmess"),
            self.manager._credential_signature(profile_id, after, "vmess"),
        )

    def test_xray_config_uses_protocol_specific_client_ids(self):
        custom_id = "Telegram-ID-IRAN5090"
        for family, protocol in {
            "vless": "vless-ws",
            "vmess": "vmess-ws",
        }.items():
            with self.subTest(family=family):
                profile = user(
                    "profile-id",
                    protocol,
                    "builtin-" + protocol,
                    client_uuid=custom_id,
                )
                xray_user = self.manager._xray_user("profile-id", profile, family)
                expected_id = "profile-id" if family == "vmess" else custom_id
                self.assertEqual(xray_user["id"], expected_id)

    def test_xhttp_profiles_remain_on_the_existing_adapter(self):
        for protocol in (
            "vless-xhttp-packet-up", "vless-xhttp-stream-up",
            "vmess-xhttp-packet-up", "vmess-xhttp-stream-up",
            "trojan-xhttp-packet-up", "trojan-xhttp-stream-up",
        ):
            with self.subTest(protocol=protocol):
                self.assertFalse(self.manager._eligible("id-1", user("id-1", protocol)))

    def test_disabled_expired_or_exhausted_users_are_not_eligible(self):
        self.assertFalse(self.manager._eligible("id-1", user("id-1", "vless-ws", active=False)))
        self.assertFalse(self.manager._eligible("id-2", user("id-2", "vmess-ws", limit_bytes=100, used_bytes=100)))
        expired = (datetime.now() - timedelta(minutes=1)).isoformat()
        self.assertFalse(self.manager._eligible("id-3", user("id-3", "trojan-ws", expires_at=expired)))
        self.assertFalse(self.manager._eligible("id-4", user("id-4", "vless-ws", expires_at="not-a-date")))

    def test_disabled_or_legacy_relay_profile_is_not_a_native_xray_inbound(self):
        disabled = inbound("disabled", "vless-ws", enabled=False)
        legacy_http = inbound("legacy-http", "vless-xhttp-packet-up", runtime_mode="existing-relay")
        self.assertFalse(self.manager._is_runtime_inbound(disabled))
        self.assertFalse(self.manager._is_runtime_inbound(legacy_http))

    def test_legacy_vless_listener_keeps_original_private_port_and_path(self):
        inbound_id = legacy_inbound_id("vless-ws", 443)
        legacy = inbound(
            inbound_id, "vless-ws", source="legacy-migration", runtime_mode="xray-core"
        )
        config = self.manager._base_config({}, {inbound_id: legacy})
        item = config["inbounds"][0]

        self.assertEqual(config["api"]["listen"], "127.0.0.1:10085")
        self.assertEqual(item["listen"], "127.0.0.1")
        self.assertEqual(item["port"], 10001)
        self.assertEqual(item["tag"], "omid-vless-ws")
        self.assertEqual(item["protocol"], "vless")
        self.assertEqual(item["streamSettings"]["method"], "websocket")
        self.assertEqual(item["streamSettings"]["wsSettings"]["path"], "/vless")
        self.assertEqual(item["settings"]["decryption"], "none")
        self.assertEqual(config["routing"]["rules"][0]["inboundTag"], ["omid-vless-ws"])
        self.assertEqual(config["routing"]["rules"][0]["outboundTag"], "direct")
        self.assertNotIn("firewall", config["outbounds"][0].get("settings", {}))

    def test_config_builds_separate_loopback_inbounds_for_all_four_websocket_protocols(self):
        inbound_records = {
            "legacy-vless": inbound(
                "legacy-vless", "vless-ws",
                source="legacy-migration", runtime_mode="xray-core"
            ),
            "vmess-main": inbound("vmess-main", "vmess-ws"),
            "trojan-main": inbound("trojan-main", "trojan-ws"),
            "shadowsocks-main": inbound("shadowsocks-main", "shadowsocks-ws"),
            "xhttp-not-native": inbound(
                "xhttp-not-native", "vless-xhttp-packet-up",
                runtime_mode="existing-relay"
            ),
        }
        links = {
            "11111111-1111-4111-8111-111111111111": user("1", "vless-ws", "legacy-vless"),
            "22222222-2222-4222-8222-222222222222": user("2", "vmess-ws", "vmess-main"),
            "33333333-3333-4333-8333-333333333333": user(
                "3", "trojan-ws", "trojan-main", password="trojan-secret"
            ),
            "44444444-4444-4444-8444-444444444444": user(
                "4", "vless-xhttp-packet-up", "xhttp-not-native"
            ),
            "55555555-5555-4555-8555-555555555555": user(
                "5", "shadowsocks-ws", "shadowsocks-main",
                ss_password="ss-user-secret", ss_method="aes-256-gcm"
            ),
        }

        config = self.manager._base_config(links, inbound_records)
        by_tag = {item["tag"]: item for item in config["inbounds"]}

        self.assertEqual(len(by_tag), 4)
        self.assertEqual({item["protocol"] for item in by_tag.values()}, {"vless", "vmess", "trojan", "shadowsocks"})
        self.assertTrue(all(item["listen"] == "127.0.0.1" for item in by_tag.values()))
        self.assertEqual(len({item["port"] for item in by_tag.values()}), 4)
        self.assertEqual(len({item["streamSettings"]["wsSettings"]["path"] for item in by_tag.values()}), 4)

        def item_for(profile_id):
            tag = self.manager._targets[profile_id]["tag"]
            return by_tag[tag]

        vless_users = item_for("legacy-vless")["settings"]["users"]
        vmess_users = item_for("vmess-main")["settings"]["users"]
        trojan_users = item_for("trojan-main")["settings"]["users"]
        shadowsocks_inbound = item_for("shadowsocks-main")
        shadowsocks_users = shadowsocks_inbound["settings"]["users"]
        self.assertEqual(shadowsocks_inbound["settings"]["method"], "aes-256-gcm")
        self.assertTrue(shadowsocks_inbound["settings"]["password"])
        self.assertEqual(shadowsocks_users[0]["password"], "ss-user-secret")
        self.assertEqual(shadowsocks_users[0]["method"], "aes-256-gcm")
        self.assertEqual(vless_users[0]["id"], "11111111-1111-4111-8111-111111111111")
        self.assertEqual(vmess_users[0]["id"], "22222222-2222-4222-8222-222222222222")
        self.assertEqual(trojan_users[0]["password"], "trojan-secret")
        self.assertEqual(trojan_users[0]["email"], "omid-33333333-3333-4333-8333-333333333333")

    def test_listener_allocation_does_not_move_existing_inbounds(self):
        first = inbound("first", "vless-ws")
        second = inbound("second", "vmess-ws")
        self.manager._targets = self.manager._allocate_targets({"first": first})
        original = dict(self.manager._targets["first"])

        new_target = self.manager._new_target("second", second)
        self.manager._targets["second"] = new_target

        self.assertEqual(self.manager._targets["first"], original)
        self.assertNotEqual(new_target["port"], original["port"])
        self.assertNotEqual(new_target["path"], original["path"])

    def test_default_link_without_inbound_id_maps_to_legacy_profile(self):
        inbound_id = legacy_inbound_id("vless-ws", 443)
        links = {
            "11111111-1111-4111-8111-111111111111": user(
                "11111111-1111-4111-8111-111111111111", "vless-ws"
            )
        }
        config = self.manager._base_config(links)
        self.assertEqual(len(config["inbounds"]), 1)
        self.assertEqual(
            config["inbounds"][0]["settings"]["users"][0]["id"],
            "11111111-1111-4111-8111-111111111111",
        )
        self.assertEqual(self.manager._link_inbound_id(
            "11111111-1111-4111-8111-111111111111",
            links["11111111-1111-4111-8111-111111111111"],
        ), inbound_id)


class XrayManagerReconcileTests(unittest.IsolatedAsyncioTestCase):
    async def test_changed_client_id_removes_old_runtime_user_and_adds_new_credentials(self):
        manager = XrayManager()
        inbound_id = "builtin-vless-ws"
        profile_id = "profile-123"
        inbound_record = inbound(inbound_id, "vless-ws")
        old_link = user(
            profile_id, "vless-ws", inbound_id, client_uuid="old-client-id"
        )
        new_link = dict(old_link, client_uuid="new-client-id")

        manager._inbounds = {inbound_id: inbound_record}
        manager._targets = {
            inbound_id: {
                "tag": "omid-vless-test",
                "host": "127.0.0.1",
                "port": 12001,
                "path": "/test",
                "protocol": "vless-ws",
                "family": "vless",
            }
        }
        manager._managed = {
            profile_id: (
                inbound_id,
                manager._email_for_user(profile_id, old_link),
                manager._credential_signature(profile_id, old_link, "vless"),
            )
        }
        manager._snapshot = AsyncMock(return_value=(
            {profile_id: dict(new_link)},
            {inbound_id: dict(inbound_record)},
        ))

        async def remove_user(uid):
            manager._managed.pop(uid, None)

        async def add_user(uid, link, target_inbound_id):
            manager._managed[uid] = (
                target_inbound_id,
                manager._email_for_user(uid, link),
                manager._credential_signature(uid, link, "vless"),
            )

        manager._remove_user = AsyncMock(side_effect=remove_user)
        manager._add_user = AsyncMock(side_effect=add_user)

        await manager._sync_users_locked(
            {profile_id: new_link},
            {inbound_id: inbound_record},
        )

        manager._remove_user.assert_awaited_once_with(profile_id)
        manager._add_user.assert_awaited_once_with(profile_id, new_link, inbound_id)
        self.assertEqual(
            manager._managed[profile_id][2],
            manager._credential_signature(profile_id, new_link, "vless"),
        )


if __name__ == "__main__":
    unittest.main()
