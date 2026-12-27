import unittest

import telegram_bot


class TelegramFixedInboundTests(unittest.TestCase):
    def test_create_wizard_offers_exactly_four_websocket_protocols(self):
        keyboard = telegram_bot._wizard_protocol_kb()["inline_keyboard"]
        callbacks = [
            row[0]["callback_data"]
            for row in keyboard
            if row and row[0].get("callback_data", "").startswith("w:family:")
        ]
        self.assertEqual(
            set(callbacks),
            {
                "w:family:vless",
                "w:family:vmess",
                "w:family:trojan",
                "w:family:shadowsocks",
            },
        )

        transport = telegram_bot._wizard_transport_kb("shadowsocks")["inline_keyboard"]
        transport_callbacks = [
            button["callback_data"]
            for row in transport
            for button in row
            if button.get("callback_data", "").startswith("w:transport:")
        ]
        self.assertEqual(transport_callbacks, ["w:transport:shadowsocks:ws"])
        self.assertNotIn("packet-up", str(transport))
        self.assertNotIn("stream-up", str(transport))

    def test_fixed_inbound_edit_menu_hides_protocol_transport_controls(self):
        uid = "telegram-fixed-inbound-test"
        original = dict(telegram_bot.LINKS)
        try:
            telegram_bot.LINKS.clear()
            telegram_bot.LINKS[uid] = {
                "inbound_id": "builtin-shadowsocks-ws",
                "protocol": "shadowsocks-ws",
            }
            rows = telegram_bot._edit_menu_kb(uid)["inline_keyboard"]
            callbacks = {
                button["callback_data"]
                for row in rows
                for button in row
            }
            self.assertIn(f"e:uid:{uid}", callbacks)
            self.assertNotIn(f"e:fp:{uid}", callbacks)
            self.assertNotIn(f"e:alpn:{uid}", callbacks)
            self.assertNotIn(f"e:port:{uid}", callbacks)
        finally:
            telegram_bot.LINKS.clear()
            telegram_bot.LINKS.update(original)

    def test_shadowsocks_and_custom_uid_are_named_correctly_in_bot(self):
        uid = "11111111-2222-4333-8444-555555555555"
        profile = {
            "label": "Telegram user",
            "protocol": "shadowsocks-ws",
            "inbound_id": "builtin-shadowsocks-ws",
            "custom_uid": "telegram-12345-iran5090",
            "active": True,
            "limit_bytes": 0,
            "used_bytes": 0,
            "speed_limit_bytes": 0,
            "ip_limit": 0,
            "expires_at": None,
        }
        detail = telegram_bot._format_detail(uid, profile)
        self.assertIn("Shadowsocks", detail)
        self.assertIn("Xray UID", detail)
        self.assertIn("telegram-12345-iran5090", detail)
        self.assertNotIn("VLESS", detail)

        summary = telegram_bot._wizard_summary({
            "label": "Telegram user",
            "protocol": "shadowsocks-ws",
            "custom_uid": "telegram-12345-iran5090",
            "limit_bytes": 0,
            "speed_limit_bytes": 0,
            "ip_limit": 0,
            "expires_days": 0,
        })
        self.assertIn("Shadowsocks", summary)
        self.assertIn("telegram-12345-iran5090", summary)
        self.assertNotIn("Fingerprint", summary)
        self.assertNotIn("ALPN", summary)


if __name__ == "__main__":
    unittest.main()
