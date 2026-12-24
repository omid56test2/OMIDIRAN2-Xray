import unittest
from datetime import datetime, timedelta

from xray_manager import XrayManager


class XrayManagerTests(unittest.TestCase):
    def setUp(self):
        self.manager = XrayManager()

    def test_only_active_vless_websocket_links_are_eligible(self):
        self.assertTrue(self.manager._eligible("id-1", {
            "protocol": "vless-ws", "active": True,
            "limit_bytes": 0, "used_bytes": 0, "expires_at": None,
        }))
        self.assertFalse(self.manager._eligible("id-2", {
            "protocol": "vless-xhttp-packet-up", "active": True,
        }))
        self.assertFalse(self.manager._eligible("id-3", {
            "protocol": "vless-ws", "active": False,
        }))

    def test_quota_and_expiry_are_enforced_before_user_sync(self):
        self.assertFalse(self.manager._eligible("id-1", {
            "protocol": "vless-ws", "active": True,
            "limit_bytes": 100, "used_bytes": 100,
        }))
        expired = (datetime.now() - timedelta(minutes=1)).isoformat()
        self.assertFalse(self.manager._eligible("id-2", {
            "protocol": "vless-ws", "active": True,
            "expires_at": expired,
        }))
        self.assertFalse(self.manager._eligible("id-3", {
            "protocol": "vless-ws", "active": True,
            "expires_at": "not-a-date",
        }))

    def test_xray_listeners_are_loopback_only(self):
        config = self.manager._base_config({})
        inbound = config["inbounds"][0]
        self.assertEqual(config["api"]["listen"], "127.0.0.1:10085")
        self.assertEqual(inbound["listen"], "127.0.0.1")
        self.assertEqual(inbound["port"], 10001)
        self.assertEqual(inbound["protocol"], "vless")
        self.assertEqual(inbound["streamSettings"]["method"], "websocket")
        self.assertEqual(inbound["streamSettings"]["wsSettings"]["path"], "/vless")
        self.assertEqual(inbound["settings"]["decryption"], "none")
        self.assertEqual(
            config["routing"]["rules"][0]["inboundTag"],
            ["omid-vless-ws"],
        )
        self.assertEqual(
            config["routing"]["rules"][0]["outboundTag"],
            "direct",
        )
        # Production config intentionally keeps Xray's private-IP firewall;
        # only the CI smoke fixture adds a loopback-only allow exception.
        self.assertNotIn("firewall", config["outbounds"][0].get("settings", {}))

    def test_startup_config_contains_only_eligible_users(self):
        links = {
            "11111111-1111-4111-8111-111111111111": {
                "protocol": "vless-ws", "active": True,
            },
            "22222222-2222-4222-8222-222222222222": {
                "protocol": "vmess-ws", "active": True,
            },
        }
        users = self.manager._base_config(links)["inbounds"][0]["settings"]["users"]
        self.assertEqual(len(users), 1)
        self.assertEqual(users[0]["id"], "11111111-1111-4111-8111-111111111111")
        self.assertEqual(users[0]["email"], "omid-11111111-1111-4111-8111-111111111111")


if __name__ == "__main__":
    unittest.main()
