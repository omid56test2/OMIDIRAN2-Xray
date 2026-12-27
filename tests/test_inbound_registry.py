import unittest

from inbound_registry import (
    BUILTIN_INBOUND_IDS,
    BUILTIN_INBOUND_SPECS,
    SUPPORTED_PROTOCOLS,
    create_inbound_record,
    ensure_builtin_inbounds,
    ensure_legacy_inbound,
    legacy_inbound_id,
    migrate_legacy_links,
)


class InboundRegistryTests(unittest.TestCase):
    def test_all_existing_protocol_combinations_migrate(self):
        links = {
            f"user-{index}": {
                "protocol": protocol,
                "port": 443,
                "uuid": f"uuid-{index}",
                "password": f"password-{index}",
                "sub_token": f"token-{index}",
                "used_bytes": index * 100,
            }
            for index, protocol in enumerate(SUPPORTED_PROTOCOLS)
        }
        original_credentials = {
            uid: (link["uuid"], link["password"], link["sub_token"], link["used_bytes"])
            for uid, link in links.items()
        }

        inbounds = migrate_legacy_links(links)

        self.assertEqual(len(inbounds), len(SUPPORTED_PROTOCOLS))
        for index, protocol in enumerate(SUPPORTED_PROTOCOLS):
            uid = f"user-{index}"
            self.assertEqual(links[uid]["inbound_id"], legacy_inbound_id(protocol, 443))
            self.assertIn(links[uid]["inbound_id"], inbounds)
            self.assertEqual(
                (links[uid]["uuid"], links[uid]["password"], links[uid]["sub_token"], links[uid]["used_bytes"]),
                original_credentials[uid],
            )

    def test_migration_is_idempotent(self):
        links = {"a": {"protocol": "vless-ws", "port": 443}}
        first = migrate_legacy_links(links)
        second = migrate_legacy_links(links, first)
        self.assertEqual(set(first), set(second))
        self.assertEqual(len(second), 1)

    def test_existing_assignment_is_preserved(self):
        inbound = {
            "id": "custom-inbound",
            "remark": "Custom",
            "protocol": "vless-ws",
            "port": 443,
        }
        links = {"a": {"protocol": "vless-ws", "port": 443, "inbound_id": "custom-inbound"}}
        result = migrate_legacy_links(links, {"custom-inbound": inbound})
        self.assertEqual(links["a"]["inbound_id"], "custom-inbound")
        self.assertEqual(set(result), {"custom-inbound"})

    def test_legacy_inbound_id_is_stable(self):
        self.assertEqual(legacy_inbound_id("vless-ws", 443), legacy_inbound_id("vless-ws", 443))
        self.assertNotEqual(legacy_inbound_id("vless-ws", 443), legacy_inbound_id("vmess-ws", 443))

    def test_create_inbound_validates_supported_protocol_and_tls(self):
        record = create_inbound_record({
            "remark": "Main VLESS",
            "protocol": "vless-ws",
            "port": 443,
            "security": "tls",
        })
        self.assertEqual(record["protocol"], "vless-ws")
        self.assertEqual(record["transport"], "ws")
        self.assertEqual(record["runtime_mode"], "xray-core")

        shadowsocks = create_inbound_record({
            "remark": "Main Shadowsocks",
            "protocol": "shadowsocks-ws",
            "port": 443,
            "security": "tls",
        })
        self.assertEqual(shadowsocks["runtime_mode"], "xray-core")
        self.assertEqual(shadowsocks["ss_method"], "aes-256-gcm")
        self.assertTrue(shadowsocks["ss_master_password"])

        # Legacy XHTTP is still recognized for state migration, but is no
        # longer offered as a selectable new Inbound.
        with self.assertRaises(ValueError):
            create_inbound_record({
                "remark": "XHTTP",
                "protocol": "vless-xhttp-packet-up",
                "port": 443,
                "security": "tls",
            })
        with self.assertRaises(ValueError):
            create_inbound_record({"remark": "bad", "protocol": "vless-httpupgrade", "port": 443})
        with self.assertRaises(ValueError):
            create_inbound_record({"remark": "bad", "protocol": "vless-ws", "port": 443, "security": "reality"})

    def test_builtin_inbounds_are_exactly_four_fixed_and_idempotent(self):
        inbounds = {}
        links = {}

        self.assertTrue(ensure_builtin_inbounds(inbounds, links))
        self.assertEqual(tuple(inbounds), BUILTIN_INBOUND_IDS)
        self.assertEqual(len(inbounds), 4)
        self.assertEqual(
            [inbounds[item]["protocol"] for item in BUILTIN_INBOUND_IDS],
            ["vless-ws", "vmess-ws", "trojan-ws", "shadowsocks-ws"],
        )
        self.assertTrue(all(inbound["readonly"] for inbound in inbounds.values()))
        self.assertTrue(all(inbound["managed_by_system"] for inbound in inbounds.values()))
        self.assertTrue(all(inbound["source"] == "builtin" for inbound in inbounds.values()))
        self.assertTrue(all(inbound["enabled"] for inbound in inbounds.values()))
        self.assertTrue(all(inbound["port"] == 443 for inbound in inbounds.values()))

        shadowsocks_id = BUILTIN_INBOUND_IDS[-1]
        master_password = inbounds[shadowsocks_id]["ss_master_password"]
        self.assertEqual(inbounds[shadowsocks_id]["ss_method"], "aes-256-gcm")
        self.assertEqual(inbounds[shadowsocks_id]["path_template"], "/ws/shadowsocks/{UUID}")

        self.assertFalse(ensure_builtin_inbounds(inbounds, links))
        self.assertEqual(inbounds[shadowsocks_id]["ss_master_password"], master_password)

    def test_builtin_migration_preserves_user_credentials_and_legacy_xhttp(self):
        protocols = ("vless-ws", "vmess-ws", "trojan-ws", "shadowsocks-ws")
        links = {}
        old_inbounds = {}
        expected = {}
        for index, protocol in enumerate(protocols):
            uid = f"user-{index}"
            old_id = f"old-inbound-{index}"
            links[uid] = {
                "uuid": f"uuid-{index}",
                "protocol": protocol,
                "inbound_id": old_id,
                "password": f"trojan-password-{index}",
                "ss_password": f"ss-password-{index}",
                "ss_method": "aes-256-gcm",
                "sub_token": f"token-{index}",
                "used_bytes": 1000 + index,
                "limit_bytes": 5000 + index,
                "expires_at": f"2030-01-0{index + 1}T00:00:00",
            }
            old_inbounds[old_id] = {
                "id": old_id,
                "protocol": protocol,
                "source": "panel",
                "remark": f"Old {protocol}",
            }
            expected[uid] = {
                key: value
                for key, value in links[uid].items()
                if key in {
                    "uuid", "password", "ss_password", "ss_method",
                    "sub_token", "used_bytes", "limit_bytes", "expires_at",
                }
            }

        xhttp_id = "legacy-xhttp"
        old_inbounds[xhttp_id] = {
            "id": xhttp_id,
            "protocol": "vless-xhttp-packet-up",
            "source": "legacy-migration",
            "runtime_mode": "existing-relay",
        }
        links["legacy-xhttp-user"] = {
            "protocol": "vless-xhttp-packet-up",
            "inbound_id": xhttp_id,
            "uuid": "legacy-xhttp-uuid",
            "used_bytes": 999,
        }

        ensure_builtin_inbounds(old_inbounds, links)

        for index, protocol in enumerate(protocols):
            uid = f"user-{index}"
            self.assertEqual(links[uid]["inbound_id"], BUILTIN_INBOUND_SPECS[index]["id"])
            self.assertEqual(
                {key: links[uid][key] for key in expected[uid]},
                expected[uid],
            )
            self.assertEqual(links[uid]["user_group_id"], uid)
            self.assertEqual(links[uid]["custom_uid"], "")

        self.assertIn(xhttp_id, old_inbounds)
        self.assertEqual(links["legacy-xhttp-user"]["inbound_id"], xhttp_id)
        self.assertEqual(
            set(old_inbounds) & set(BUILTIN_INBOUND_IDS),
            set(BUILTIN_INBOUND_IDS),
        )
        self.assertFalse(any(key.startswith("old-inbound-") for key in old_inbounds))

    def test_one_user_sub_token_is_migrated_to_every_profile(self):
        inbounds = {}
        links = {
            "profile-vless": {
                "protocol": "vless-ws",
                "inbound_id": "old-vless-ws",
                "user_group_id": "one-logical-user",
                "sub_token": "OMID-SHARED",
                "used_bytes": 100,
            },
            "profile-ss": {
                "protocol": "shadowsocks-ws",
                "inbound_id": "old-shadowsocks-ws",
                "user_group_id": "one-logical-user",
                "sub_token": "",
                "used_bytes": 200,
            },
        }
        changed = ensure_builtin_inbounds(inbounds, links)
        self.assertTrue(changed)
        self.assertEqual(links["profile-vless"]["sub_token"], "OMID-SHARED")
        self.assertEqual(links["profile-ss"]["sub_token"], "OMID-SHARED")
        self.assertEqual(links["profile-vless"]["user_group_id"], links["profile-ss"]["user_group_id"])

    def test_bad_port_is_rejected(self):
        with self.assertRaises(ValueError):
            create_inbound_record({"remark": "bad", "protocol": "vless-ws", "port": 70000})


if __name__ == "__main__":
    unittest.main()
