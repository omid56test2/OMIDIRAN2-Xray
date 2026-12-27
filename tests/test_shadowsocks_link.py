import base64
import unittest
from urllib.parse import parse_qs, unquote, urlsplit

import main


class ShadowsocksShareLinkTests(unittest.TestCase):
    def test_sip002_link_imports_all_v2ray_plugin_options(self):
        uid = "4d5b85d9-72bf-4a72-998b-81a97bd5c8f8"
        host = "omid-iran.go.altare.global"
        password = uid
        remark = "Spider-omid iran Shadowsocks"

        link = main.generate_shadowsocks_link(
            password=password,
            host=host,
            remark=remark,
            port=443,
            uid=uid,
        )

        parsed = urlsplit(link)
        self.assertEqual(parsed.scheme, "ss")
        self.assertEqual(parsed.hostname, host)
        self.assertEqual(parsed.port, 443)
        self.assertEqual(parsed.path, "")
        self.assertEqual(unquote(parsed.fragment), remark)

        encoded_credentials = parsed.username
        decoded_credentials = base64.b64decode(
            encoded_credentials + "=" * (-len(encoded_credentials) % 4)
        ).decode("utf-8")
        self.assertEqual(decoded_credentials, f"aes-256-gcm:{password}")

        plugin = parse_qs(parsed.query).get("plugin", [])
        self.assertEqual(len(plugin), 1)
        self.assertEqual(
            plugin[0],
            (
                "v2ray-plugin;mode=websocket;"
                f"host={host};"
                f"path=/ws/shadowsocks/{uid};"
                "tls;mux=0"
            ),
        )

    def test_shadowsocks_protocol_survives_normalization_and_dispatch(self):
        uid = "4d5b85d9-72bf-4a72-998b-81a97bd5c8f8"
        link_record = {
            "protocol": "shadowsocks-ws",
            "ss_password": "test-shadowsocks-secret",
            "ss_method": "aes-256-gcm",
            "label": "Shadowsocks regression",
            "port": 443,
        }

        self.assertEqual(main.normalize_protocol("shadowsocks-ws"), "shadowsocks-ws")
        self.assertEqual(main.split_protocol("shadowsocks-ws"), ("shadowsocks", "ws"))

        share_link = main.vless_link_for_link(
            link_record,
            uid,
            "staging.example.test",
        )
        self.assertTrue(share_link.startswith("ss://"), share_link)
        self.assertFalse(share_link.startswith("vless://"), share_link)
        parsed = urlsplit(share_link)
        self.assertEqual(parsed.scheme, "ss")
        plugin = parse_qs(parsed.query).get("plugin", [])
        self.assertEqual(len(plugin), 1)
        self.assertIn(f"path=/ws/shadowsocks/{uid}", plugin[0])

    def test_public_plugin_path_is_registered_and_legacy_path_remains(self):
        route_paths = {route.path for route in main.app.routes}
        self.assertIn("/ws/shadowsocks/{uuid}", route_paths)
        self.assertIn("/shadowsocks/{uuid}", route_paths)


if __name__ == "__main__":
    unittest.main()
