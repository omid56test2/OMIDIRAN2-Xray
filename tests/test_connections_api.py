"""Live connection snapshots and stable logical-account traffic tests."""
from __future__ import annotations

import unittest
from datetime import datetime, timedelta

import main


class LiveConnectionsApiTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.original_links = dict(main.LINKS)
        self.original_connections = dict(main.connections)
        self.original_inbounds = dict(main.INBOUNDS)

        main.LINKS.clear()
        main.connections.clear()
        main.INBOUNDS.clear()

        main.LINKS.update({
            "alice-vless": {
                "user_group_id": "alice-user",
                "label": "Alice",
                "protocol": "vless-ws",
                "inbound_id": "builtin-vless-ws",
                "used_bytes": 100,
                "limit_bytes": 1000,
                "ip_limit": 2,
            },
            "alice-vmess": {
                "user_group_id": "alice-user",
                "label": "Alice",
                "protocol": "vmess-ws",
                "inbound_id": "builtin-vmess-ws",
                "used_bytes": 200,
                "limit_bytes": 1000,
                "ip_limit": 2,
            },
            "bob-trojan": {
                "user_group_id": "bob-user",
                "label": "Bob",
                "protocol": "trojan-ws",
                "inbound_id": "builtin-trojan-ws",
                "used_bytes": 40,
                "limit_bytes": 0,
                "ip_limit": 0,
            },
        })
        main.INBOUNDS.update({
            "builtin-vless-ws": {"id": "builtin-vless-ws", "remark": "VLESS · WS"},
            "builtin-vmess-ws": {"id": "builtin-vmess-ws", "remark": "VMess · WS"},
            "builtin-trojan-ws": {"id": "builtin-trojan-ws", "remark": "Trojan · WS"},
        })

        now = datetime.now().isoformat()
        older = (datetime.now() - timedelta(minutes=3)).isoformat()
        main.connections.update({
            "session-a1": {
                "uuid": "alice-vless", "ip": "203.0.113.10",
                "transport": "vless-ws", "connected_at": older, "bytes": 123,
            },
            "session-a2": {
                "uuid": "alice-vmess", "ip": "203.0.113.10",
                "transport": "vmess-ws", "connected_at": now, "bytes": 200,
            },
            "session-b1": {
                "uuid": "bob-trojan", "ip": "198.51.100.8",
                "transport": "trojan-ws", "connected_at": now, "bytes": 55,
            },
        })

    def tearDown(self):
        main.LINKS.clear()
        main.LINKS.update(self.original_links)
        main.connections.clear()
        main.connections.update(self.original_connections)
        main.INBOUNDS.clear()
        main.INBOUNDS.update(self.original_inbounds)

    async def test_sessions_are_separate_and_account_usage_is_grouped_stably(self):
        response = await main.get_connections(None)

        self.assertEqual(response["raw_count"], 3)
        self.assertEqual(response["count"], 2)  # two distinct source IPs
        self.assertEqual(response["active_users"], 2)
        self.assertEqual(response["total_session_bytes"], 378)
        self.assertEqual(len(response["sessions"]), 3)

        alice_sessions = [s for s in response["sessions"] if s["user_id"] == "alice-user"]
        self.assertEqual(len(alice_sessions), 2)
        for session in alice_sessions:
            self.assertEqual(session["label"], "Alice")
            self.assertEqual(session["user_used_bytes"], 300)
            self.assertEqual(session["user_limit_bytes"], 1000)
            self.assertEqual(session["user_usage_percent"], 30.0)
            self.assertEqual(session["user_connection_count"], 2)
            self.assertEqual(session["user_connected_ips"], 1)

        bob = next(s for s in response["sessions"] if s["user_id"] == "bob-user")
        self.assertEqual(bob["user_used_bytes"], 40)
        self.assertEqual(bob["user_limit_bytes"], 0)
        self.assertIsNone(bob["user_usage_percent"])
        self.assertEqual(bob["profile_label"], "Trojan · WS")

        # Legacy IP aggregation remains available for clients using the old shape.
        ip_row = next(c for c in response["connections"] if c["ip"] == "203.0.113.10")
        self.assertEqual(ip_row["sessions"], 2)
        self.assertEqual(ip_row["bytes"], 323)
        self.assertEqual(ip_row["labels"], ["Alice"])

    async def test_native_webproxy_session_keeps_user_identity_if_original_profile_was_removed(self):
        main.INBOUNDS["builtin-telegram-webproxy"] = {
            "id": "builtin-telegram-webproxy",
            "remark": "Telegram Web Proxy",
        }
        main.connections["native-webproxy-session"] = {
            "uuid": "deleted-primary-profile",
            "user_id": "alice-user",
            "ip": "203.0.113.10",
            "transport": "telegram-webproxy",
            "protocol": "telegram-webproxy",
            "inbound_id": "builtin-telegram-webproxy",
            "connected_at": datetime.now().isoformat(),
            "bytes": 50,
        }

        response = await main.get_connections(None)
        session = next(
            item for item in response["sessions"]
            if item["connection_id"] == "native-webproxy-session"
        )

        self.assertEqual(session["user_id"], "alice-user")
        self.assertEqual(session["label"], "Alice")
        self.assertEqual(session["protocol"], "telegram-webproxy")
        self.assertEqual(session["profile_label"], "Telegram Web Proxy")
        self.assertEqual(session["user_used_bytes"], 300)

    async def test_session_snapshot_is_detached_from_live_registry(self):
        response = await main.get_connections(None)
        session = next(s for s in response["sessions"] if s["connection_id"] == "session-a1")

        main.connections["session-a1"]["bytes"] = 9999
        main.LINKS["alice-vless"]["used_bytes"] = 777

        self.assertEqual(session["bytes"], 123)
        self.assertEqual(session["user_used_bytes"], 300)

    async def test_invalid_byte_counters_are_safely_reported_as_zero(self):
        main.connections["session-a1"]["bytes"] = "not-a-number"
        response = await main.get_connections(None)

        session = next(s for s in response["sessions"] if s["connection_id"] == "session-a1")
        self.assertEqual(session["bytes"], 0)
        self.assertEqual(session["bytes_fmt"], "0 B")


if __name__ == "__main__":
    unittest.main()
