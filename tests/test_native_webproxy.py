from __future__ import annotations

import asyncio
import hashlib
import os
import re
import shutil
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

import main
from webproxy import native_relay as relay


def make_client_material(secret: bytes, dc_tag: int = 0xEFEFEFEF, dc_id: int = 2):
    nonce = bytearray(os.urandom(64))
    struct.pack_into("<I", nonce, 56, dc_tag)
    struct.pack_into("<h", nonce, 60, dc_id)
    nonce[62] = nonce[63] = 0
    material = bytes(nonce[8:56])
    reverse = material[::-1]
    sender = relay.AesCtr(
        hashlib.sha256(material[:32] + secret).digest(),
        material[32:48],
    )
    packet_ciphertext = sender.update(bytes(nonce))
    packet = bytes(nonce[:56]) + packet_ciphertext[56:64]
    receiver = relay.AesCtr(
        hashlib.sha256(reverse[:32] + secret).digest(),
        reverse[32:48],
    )
    return packet, sender, receiver


class NativeRelayCryptoTests(unittest.TestCase):
    def test_rendered_bridge_javascript_parses_when_node_is_available(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js is not installed in this test environment")
        html, _csp = relay.render_bridge_page(
            "proxy.example.test", "b" * 43
        )
        match = re.search(
            r'<script nonce="[^"]+">([\\s\\S]*?)</script>',
            html,
        )
        self.assertIsNotNone(match, "rendered bridge script was not found")
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", suffix=".js", delete=False
        ) as handle:
            handle.write(match.group(1))
            script_path = handle.name
        try:
            result = subprocess.run(
                [node, "--check", script_path],
                capture_output=True,
                text=True,
                check=False,
            )
        finally:
            os.unlink(script_path)
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)

    def test_user_handshake_is_validated_and_directional_ciphers_continue(self):
        secret = bytes.fromhex("00112233445566778899aabbccddeeff")
        packet, client_uplink, client_downlink = make_client_material(secret)
        decoded = relay.decode_client_handshake(packet, secret)
        self.assertEqual(decoded.dc_tag, 0xEFEFEFEF)
        self.assertEqual(decoded.dc_id, 2)

        clear_uplink = b"private MTProto application bytes"
        encrypted_uplink = client_uplink.update(clear_uplink)
        self.assertEqual(decoded.inbound.update(encrypted_uplink), clear_uplink)

        clear_downlink = b"Telegram response payload"
        encrypted_downlink = client_downlink.update(clear_downlink)
        self.assertEqual(decoded.outbound.update(encrypted_downlink), clear_downlink)

    def test_bad_user_secret_or_bad_handshake_is_rejected(self):
        secret = bytes.fromhex("00112233445566778899aabbccddeeff")
        packet, _, _ = make_client_material(secret)
        wrong_secret = bytes.fromhex("ffeeddccbbaa99887766554433221100")
        with self.assertRaises(ValueError):
            relay.decode_client_handshake(packet, wrong_secret)
        with self.assertRaises(ValueError):
            relay.decode_client_handshake(packet[:-1], secret)

    def test_backend_handshake_is_rewritten_for_the_private_backend_secret(self):
        backend_secret = bytes.fromhex("aabbccddeeff00112233445566778899")
        generated = relay.create_backend_handshake(0xEFEFEFEF, 4, backend_secret)
        packet = generated.handshake
        self.assertEqual(len(packet), 64)

        material = packet[8:56]
        reverse = material[::-1]
        backend_receive = relay.AesCtr(
            hashlib.sha256(material[:32] + backend_secret).digest(),
            material[32:48],
        )
        clear = backend_receive.update(packet)
        self.assertEqual(struct.unpack("<I", clear[56:60])[0], 0xEFEFEFEF)
        self.assertEqual(struct.unpack("<h", clear[60:62])[0], 4)
        self.assertEqual(clear[62:64], b"\x00\x00")

        payload = b"translated uplink"
        encrypted = generated.outbound.update(payload)
        self.assertEqual(backend_receive.update(encrypted), payload)

        backend_reply = b"translated downlink"
        encrypt_reply = relay.AesCtr(
            hashlib.sha256(reverse[:32] + backend_secret).digest(),
            reverse[32:48],
        )
        self.assertEqual(generated.inbound.update(encrypt_reply.update(backend_reply)), backend_reply)

    def test_frames_reject_oversized_and_truncated_batches(self):
        frame = relay.encode_frame(relay.FRAME_DATA, 17, b"abc")
        self.assertEqual(relay.parse_frames(frame), [(relay.FRAME_DATA, 17, b"abc")])
        with self.assertRaises(relay.RelayProtocolError):
            relay.parse_frames(frame[:-1])
        with self.assertRaises(relay.RelayProtocolError):
            relay.parse_frames(b"")

    def test_bootstrap_and_session_tokens_are_host_bound_and_expiring(self):
        key = b"k" * 32
        bootstrap = relay.create_bootstrap_token(key, "user_12345678901234567890", "proxy.example.test")
        verified = relay.verify_bootstrap_token(key, bootstrap, "proxy.example.test")
        self.assertIsNotNone(verified)
        self.assertEqual(verified[0], "user_12345678901234567890")
        self.assertIsNone(relay.verify_bootstrap_token(key, bootstrap, "other.example.test"))

        session_token = relay.create_session_token(key, "proxy.example.test")
        self.assertEqual(len(session_token), 43)
        self.assertTrue(relay.verify_session_token(key, "proxy.example.test", session_token))
        self.assertFalse(relay.verify_session_token(key, "other.example.test", session_token))

    def test_bridge_attaches_websocket_before_delivering_welcome(self):
        # The Telegram Web Proxy client may open streams immediately after
        # WELCOME. The server-side session must therefore already have its
        # carrier attached before the bridge forwards that frame.
        open_at = relay.BRIDGE_HTML.index("await openCarrier();")
        welcome_at = relay.BRIDGE_HTML.index("deliver(welcome);")
        self.assertLess(open_at, welcome_at)
        self.assertIn("return new Promise((resolve,reject)=>{", relay.BRIDGE_HTML)
        self.assertIn("websocket closed during setup", relay.BRIDGE_HTML)

    def test_bridge_requires_canonical_android_nonce_and_loopback_parent_origin(self):
        self.assertIn(
            "const androidNonce=/^#android=([A-Za-z0-9_-]{43})$/.exec(location.hash)?.[1]||'';",
            relay.BRIDGE_HTML,
        )
        self.assertIn("source.origin!==event.origin", relay.BRIDGE_HTML)
        self.assertIn("keys.length!==2", relay.BRIDGE_HTML)
        self.assertIn("source.hostname!=='127.0.0.1'", relay.BRIDGE_HTML)

    def test_bridge_releases_server_session_when_carrier_fails(self):
        html, _csp = relay.render_bridge_page(
            "proxy.example.test", "bootstrap-token-for-rendering"
        )
        self.assertIn("stop(!!sessionToken)", html)
        self.assertIn("method:'DELETE'", html)
        self.assertIn("Authorization:'Bearer '+sessionToken", html)

    def test_bridge_capability_is_secret_and_host_bound(self):
        secret = bytes.fromhex("00112233445566778899aabbccddeeff")
        capability = relay.compute_bridge_capability(secret, "proxy.example.test")
        self.assertEqual(len(capability), 43)
        self.assertTrue(relay.capability_matches(capability, secret, "proxy.example.test"))
        self.assertFalse(relay.capability_matches(capability, secret, "other.example.test"))


class NativeRelayStreamIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_bidirectional_stream_translates_user_secret_to_one_backend_secret(self):
        user_secret = bytes.fromhex("00112233445566778899aabbccddeeff")
        backend_secret = bytes.fromhex("aabbccddeeff00112233445566778899")
        app_payload = b"client payload carried through the translated MTProxy stream"
        telegram_payload = b"response from the fake Telegram-facing backend"
        packet, client_uplink, client_downlink = make_client_material(user_secret)

        observed = {"handshake": None, "payload": None}
        received = asyncio.Event()
        throttled = []
        accounted = []

        async def throttle_bytes(user_id, amount):
            throttled.append((user_id, amount))

        async def account_bytes(user_id, uplink, downlink, token, atomic):
            amount = uplink + downlink
            accounted.append((user_id, amount, atomic))
            return amount

        async def fake_backend(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
            try:
                backend_hello = await asyncio.wait_for(reader.readexactly(64), 2)
                material = backend_hello[8:56]
                reverse = material[::-1]
                inbound = relay.AesCtr(
                    hashlib.sha256(material[:32] + backend_secret).digest(),
                    material[32:48],
                )
                clear_hello = inbound.update(backend_hello)
                observed["handshake"] = clear_hello
                encrypted_payload = await asyncio.wait_for(reader.readexactly(len(app_payload)), 2)
                observed["payload"] = inbound.update(encrypted_payload)

                outbound = relay.AesCtr(
                    hashlib.sha256(reverse[:32] + backend_secret).digest(),
                    reverse[32:48],
                )
                # Telegram's response stream continues directly with encrypted
                # application bytes; it does not send a second 64-byte client HELLO.
                writer.write(outbound.update(telegram_payload))
                await writer.drain()
                received.set()
                await asyncio.sleep(0.1)
            except Exception:
                received.set()
                raise
            finally:
                writer.close()
                await writer.wait_closed()

        server = await asyncio.start_server(fake_backend, "127.0.0.1", 0)
        backend_port = int(server.sockets[0].getsockname()[1])
        sent_batches: list[bytes] = []

        async def send_to_websocket(batch: bytes):
            sent_batches.append(batch)

        session = relay.RelaySession(
            "s" * 43,
            "user_12345678901234567890",
            user_secret,
            backend_secret,
            "127.0.0.1",
            backend_port,
            is_authorized=lambda _uid: True,
            on_throttle=throttle_bytes,
            on_bytes=account_bytes,
        )
        self.assertTrue(await session.attach(send_to_websocket))
        encrypted_app_payload = client_uplink.update(app_payload)
        await session.on_ws_message(
            relay.encode_frame(relay.FRAME_OPEN, 1)
            + relay.encode_frame(relay.FRAME_DATA, 1, packet + encrypted_app_payload)
        )

        await asyncio.wait_for(received.wait(), 3)
        await asyncio.sleep(0.1)
        self.assertIsNotNone(observed["handshake"])
        self.assertEqual(struct.unpack("<I", observed["handshake"][56:60])[0], 0xEFEFEFEF)
        self.assertEqual(struct.unpack("<h", observed["handshake"][60:62])[0], 2)
        self.assertEqual(observed["payload"], app_payload)

        decoded_downlink = []
        for batch in sent_batches:
            for frame_type, stream_id, payload in relay.parse_frames(batch):
                if frame_type == relay.FRAME_DATA and stream_id == 1:
                    decoded_downlink.append(client_downlink.update(payload))
        decoded_response = b"".join(decoded_downlink)
        self.assertEqual(decoded_response, telegram_payload)
        self.assertIn((session.user_id, 64), throttled)
        self.assertIn((session.user_id, len(app_payload)), throttled)
        self.assertIn((session.user_id, len(telegram_payload)), throttled)
        self.assertIn((session.user_id, 64, True), accounted)
        self.assertIn((session.user_id, len(app_payload), False), accounted)
        self.assertIn((session.user_id, len(telegram_payload), False), accounted)

        await session.shutdown("test_complete")
        server.close()
        await server.wait_closed()

    async def test_open_stream_without_a_complete_handshake_expires(self):
        session = relay.RelaySession(
            "h" * 43,
            "user_12345678901234567890",
            b"a" * 16,
            b"b" * 16,
            "127.0.0.1",
            2398,
        )
        sent_batches = []

        async def sender(data):
            sent_batches.append(data)

        await session.attach(sender)
        with patch.object(relay, "HANDSHAKE_TIMEOUT_SECONDS", 0.01):
            await session.on_ws_message(relay.encode_frame(relay.FRAME_OPEN, 9))
            await asyncio.sleep(0.05)

        self.assertNotIn(9, session.streams)
        emitted = [
            (kind, stream_id)
            for batch in sent_batches
            for kind, stream_id, _payload in relay.parse_frames(batch)
        ]
        self.assertIn((relay.FRAME_CLOSE, 9), emitted)
        await session.shutdown("handshake_timeout_test")

    async def test_assignment_revocation_authorizer_closes_streams(self):
        backend_secret = b"b" * 16
        user_secret = b"a" * 16
        allowed = {"value": True}
        session = relay.RelaySession(
            "t" * 43,
            "user_12345678901234567890",
            user_secret,
            backend_secret,
            "127.0.0.1",
            1,
            is_authorized=lambda _uid: allowed["value"],
        )
        await session.attach(lambda _data: asyncio.sleep(0))
        allowed["value"] = False
        await session.on_ws_message(relay.encode_frame(relay.FRAME_OPEN, 4))
        self.assertTrue(session.closed)


class NativeRelayRegistryCapacityTests(unittest.IsolatedAsyncioTestCase):
    def test_global_pending_queue_budget_is_enforced_and_released(self):
        registry = relay.SessionRegistry(lambda: b"k" * 32)
        with patch.object(relay, "MAX_PENDING_BYTES_GLOBAL", 10), patch.object(
            relay, "MAX_PENDING_ITEMS_GLOBAL", 2
        ):
            self.assertTrue(registry._reserve_global_pending(8, 1))
            self.assertFalse(registry._reserve_global_pending(3, 1))
            registry._release_global_pending(8, 1)
            self.assertTrue(registry._reserve_global_pending(10, 2))
            self.assertFalse(registry._reserve_global_pending(0, 1))
            registry._release_global_pending(10, 2)
            self.assertEqual(registry._pending_global_bytes, 0)
            self.assertEqual(registry._pending_global_items, 0)

    async def test_global_and_per_user_session_limits_are_enforced(self):
        registry = relay.SessionRegistry(lambda: b"k" * 32)
        with patch.object(relay, "MAX_LIVE_SESSIONS", 2), patch.object(
            relay, "MAX_SESSIONS_PER_USER", 1
        ):
            first = await registry.create(
                "proxy.example.test", "user-one",
                b"a" * 16, b"b" * 16, "127.0.0.1", 2398,
            )
            duplicate_user = await registry.create(
                "proxy.example.test", "user-one",
                b"a" * 16, b"b" * 16, "127.0.0.1", 2398,
            )
            second_user = await registry.create(
                "proxy.example.test", "user-two",
                b"c" * 16, b"b" * 16, "127.0.0.1", 2398,
            )
            global_overflow = await registry.create(
                "proxy.example.test", "user-three",
                b"d" * 16, b"b" * 16, "127.0.0.1", 2398,
            )

        self.assertIsNotNone(first)
        self.assertIsNone(duplicate_user)
        self.assertIsNotNone(second_user)
        self.assertIsNone(global_overflow)
        self.assertEqual(await registry.count(), 2)
        await registry.shutdown_all("capacity_test")


class NativeRelayAssignmentIntegrationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.original_links = dict(main.LINKS)
        self.original_inbounds = dict(main.INBOUNDS)
        self.original_assignments = dict(main.WEBPROXY_ASSIGNMENTS)
        self.original_dirty = main.WEBPROXY_RUNTIME_DIRTY
        self.original_total_bytes = main.stats.get("total_bytes", 0)
        self.original_hourly_traffic = dict(main.hourly_traffic)
        main.LINKS.clear()
        main.INBOUNDS.clear()
        main.WEBPROXY_ASSIGNMENTS.clear()
        main.WEBPROXY_RUNTIME_DIRTY = False
        self.user_id = "native-user-1234567890123456"
        main.LINKS["native-profile-1"] = {
            "user_group_id": self.user_id,
            "label": "Native User",
            "active": True,
            "limit_bytes": 0,
            "used_bytes": 0,
        }
        main.INBOUNDS[main.WEBPROXY_INBOUND_ID] = {"enabled": True}

    def tearDown(self):
        main.LINKS.clear()
        main.LINKS.update(self.original_links)
        main.INBOUNDS.clear()
        main.INBOUNDS.update(self.original_inbounds)
        main.WEBPROXY_ASSIGNMENTS.clear()
        main.WEBPROXY_ASSIGNMENTS.update(self.original_assignments)
        main.WEBPROXY_RUNTIME_DIRTY = self.original_dirty
        main.stats["total_bytes"] = self.original_total_bytes
        main.hourly_traffic.clear()
        main.hourly_traffic.update(self.original_hourly_traffic)

    async def test_native_runtime_readiness_requires_stats_and_tcp_listener(self):
        class FakeWriter:
            def __init__(self):
                self.closed = False
                self.waited = False

            def close(self):
                self.closed = True

            async def wait_closed(self):
                self.waited = True

        stats_client = type("StatsClient", (), {})()
        stats_client.get = AsyncMock(return_value=type("Response", (), {"status_code": 200})())
        writer = FakeWriter()

        with patch.dict(os.environ, {
            "WEBPROXY_NATIVE_RELAY": "1",
            "WEBPROXY_ENABLED": "1",
            "WEBPROXY_PUBLIC_HOSTNAME": "proxy.example.test",
            "WEBPROXY_STATS_PORT": "8888",
            "WEBPROXY_BACKEND_PORT": "2398",
        }, clear=False), patch.object(
            main, "_webproxy_signing_key", return_value=b"k" * 32
        ), patch.object(
            main, "_webproxy_backend_secret_bytes", return_value=b"b" * 16
        ), patch.object(
            main, "http_client", stats_client
        ), patch(
            "main.asyncio.open_connection",
            new=AsyncMock(side_effect=OSError("backend listener is down")),
        ):
            self.assertFalse(await main.webproxy_runtime_ready())

        with patch.dict(os.environ, {
            "WEBPROXY_NATIVE_RELAY": "1",
            "WEBPROXY_ENABLED": "1",
            "WEBPROXY_PUBLIC_HOSTNAME": "proxy.example.test",
            "WEBPROXY_STATS_PORT": "8888",
            "WEBPROXY_BACKEND_PORT": "2398",
        }, clear=False), patch.object(
            main, "_webproxy_signing_key", return_value=b"k" * 32
        ), patch.object(
            main, "_webproxy_backend_secret_bytes", return_value=b"b" * 16
        ), patch.object(
            main, "http_client", stats_client
        ), patch(
            "main.asyncio.open_connection",
            new=AsyncMock(return_value=(object(), writer)),
        ) as connect:
            self.assertTrue(await main.webproxy_runtime_ready())
            connect.assert_awaited_once_with("127.0.0.1", 2398)

        self.assertTrue(writer.closed)
        self.assertTrue(writer.waited)

    async def test_native_inbound_reports_backend_ready_not_end_to_end_active(self):
        request = type(
            "Request",
            (),
            {"headers": {"host": "proxy.example.test"}},
        )()
        with patch.dict(os.environ, {
            "WEBPROXY_NATIVE_RELAY": "1",
            "WEBPROXY_ENABLED": "1",
            "WEBPROXY_PUBLIC_HOSTNAME": "proxy.example.test",
        }, clear=False), patch.object(
            main, "webproxy_runtime_ready", new=AsyncMock(return_value=True)
        ):
            result = await main.list_inbounds(request, None)

        webproxy = next(
            item for item in result["inbounds"]
            if item["id"] == main.WEBPROXY_INBOUND_ID
        )
        self.assertTrue(webproxy["active"])
        self.assertEqual(webproxy["status"], "Backend ready")
        self.assertIn("not verified", webproxy["runtime_health"])

    async def test_native_user_assignment_never_requests_supervisor_reload(self):
        with patch.dict(os.environ, {
            "WEBPROXY_NATIVE_RELAY": "1",
            "WEBPROXY_ENABLED": "1",
            "WEBPROXY_PUBLIC_HOSTNAME": "proxy.example.test",
        }, clear=False), patch.object(
            main, "webproxy_runtime_ready", new=AsyncMock(return_value=True)
        ), patch.object(
            main, "save_state", new=AsyncMock()
        ), patch.object(
            main, "_request_webproxy_supervisor_reload_sync",
            side_effect=AssertionError("native assignment must not reload child processes"),
        ), patch.object(
            main, "_drop_native_webproxy_user", new=AsyncMock()
        ) as drop_user:
            await main._set_user_webproxy_assignment(self.user_id, True)
            assignment = main.WEBPROXY_ASSIGNMENTS[self.user_id]
            self.assertRegex(assignment["secret"], r"^[0-9a-f]{32}$")
            self.assertEqual(assignment["label"], "Native User")

            await main._set_user_webproxy_assignment(self.user_id, False)
            self.assertNotIn(self.user_id, main.WEBPROXY_ASSIGNMENTS)
            drop_user.assert_awaited_once_with(self.user_id, "webproxy_unassigned")

    async def test_quota_is_reserved_atomically_before_native_bytes_are_forwarded(self):
        profile = main.LINKS["native-profile-1"]
        profile["limit_bytes"] = 100
        profile["used_bytes"] = 90

        with patch.dict(os.environ, {
            "WEBPROXY_NATIVE_RELAY": "1",
            "WEBPROXY_ENABLED": "1",
            "WEBPROXY_PUBLIC_HOSTNAME": "proxy.example.test",
        }, clear=False), patch.object(main, "request_save"):
            atomic_handshake = await main._native_twp_account(
                self.user_id, 64, 0, "atomic-session", atomic=True
            )
            self.assertEqual(atomic_handshake, 0)
            self.assertEqual(profile["used_bytes"], 90)

            accepted_payload = await main._native_twp_account(
                self.user_id, 20, 0, "payload-session", atomic=False
            )
            self.assertEqual(accepted_payload, 10)
            self.assertEqual(profile["used_bytes"], 100)
            self.assertEqual(profile["up_bytes"], 10)

            rejected_payload = await main._native_twp_account(
                self.user_id, 1, 0, "payload-session", atomic=False
            )
            self.assertEqual(rejected_payload, 0)
            self.assertEqual(profile["used_bytes"], 100)

    async def test_proxy_traffic_uses_the_same_quota_as_every_user_profile(self):
        profile_a = main.LINKS["native-profile-1"]
        profile_a["limit_bytes"] = 100
        profile_a["used_bytes"] = 15
        profile_b = {
            **profile_a,
            "inbound_id": "another-inbound",
            "used_bytes": 75,
        }
        main.LINKS["native-profile-2"] = profile_b

        with patch.dict(os.environ, {
            "WEBPROXY_NATIVE_RELAY": "1",
            "WEBPROXY_ENABLED": "1",
            "WEBPROXY_PUBLIC_HOSTNAME": "proxy.example.test",
        }, clear=False), patch.object(main, "request_save"):
            accepted = await main._native_twp_account(
                self.user_id, 20, 0, "shared-quota-session"
            )

        # 15 MB on profile A + 75 MB on profile B leaves only 10 MB.
        # Web Proxy traffic is charged to the existing User profile counter;
        # it must not create or consume a separate Web Proxy quota.
        self.assertEqual(accepted, 10)
        self.assertEqual(profile_a["used_bytes"], 25)
        self.assertEqual(profile_b["used_bytes"], 75)
        self.assertEqual(main.logical_user_used_bytes(profile_a), 100)
        self.assertNotIn("webproxy_used_bytes", profile_a)
        self.assertFalse(main.is_link_allowed(profile_a))

    async def test_native_usage_is_attributed_once_to_the_logical_account(self):
        profile_a = main.LINKS["native-profile-1"]
        main.LINKS["native-profile-2"] = {
            **profile_a,
            "inbound_id": "another-inbound",
            "used_bytes": 0,
        }
        main.NATIVE_TWP_CONNECTIONS["native-session-token"] = "native-connection"
        main.connections["native-connection"] = {"bytes": 0}
        main.stats["total_bytes"] = 0

        with patch.dict(os.environ, {
            "WEBPROXY_NATIVE_RELAY": "1",
            "WEBPROXY_ENABLED": "1",
            "WEBPROXY_PUBLIC_HOSTNAME": "proxy.example.test",
        }, clear=False), patch.object(main, "request_save") as request_save:
            main.WEBPROXY_ASSIGNMENTS[self.user_id] = {"secret": "a" * 32}
            accepted = await main._native_twp_account(
                self.user_id, 120, 80, "native-session-token"
            )

        self.assertEqual(accepted, 200)
        self.assertEqual(profile_a["used_bytes"], 200)
        self.assertEqual(main.LINKS["native-profile-2"]["used_bytes"], 0)
        self.assertEqual(main.connections["native-connection"]["bytes"], 200)
        self.assertEqual(main.stats["total_bytes"], 200)
        request_save.assert_called_once()
        main.NATIVE_TWP_CONNECTIONS.pop("native-session-token", None)
        main.connections.pop("native-connection", None)


if __name__ == "__main__":
    unittest.main()
