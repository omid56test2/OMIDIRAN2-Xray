import unittest

from inbound_registry import (
    SUPPORTED_PROTOCOLS,
    create_inbound_record,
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

    def test_bad_port_is_rejected(self):
        with self.assertRaises(ValueError):
            create_inbound_record({"remark": "bad", "protocol": "vless-ws", "port": 70000})


if __name__ == "__main__":
    unittest.main()
