"""Admin credential-change endpoint security and session rotation tests."""
from __future__ import annotations

import json
import unittest
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from starlette.requests import Request

import main


def make_request(payload: dict) -> Request:
    body = json.dumps(payload).encode("utf-8")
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
        "method": "POST",
        "scheme": "https",
        "path": "/api/change-credentials",
        "raw_path": b"/api/change-credentials",
        "query_string": b"",
        "headers": [(b"host", b"panel.example.test"), (b"content-type", b"application/json")],
        "client": ("127.0.0.1", 12345),
        "server": ("panel.example.test", 443),
    }
    return Request(scope, receive)


class AdminCredentialChangeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.original_auth = dict(main.AUTH)
        main.AUTH["username"] = "old-admin"
        main.AUTH["password_hash"] = main.hash_password("OldPassword123")
        self.save_mock = AsyncMock()
        self.save_patch = patch("main.save_state", new=self.save_mock)
        self.activity_patch = patch("main.log_activity")
        self.save_patch.start()
        self.activity_patch.start()

    def tearDown(self):
        self.save_patch.stop()
        self.activity_patch.stop()
        main.AUTH.clear()
        main.AUTH.update(self.original_auth)

    async def _change(self, **overrides):
        payload = {
            "current_username": "old-admin",
            "current_password": "OldPassword123",
            "new_username": "new-admin",
            "new_password": "NewPassword456",
        }
        payload.update(overrides)
        return await main.api_change_credentials(make_request(payload), "authenticated-session")

    async def test_valid_change_requires_both_current_credentials_and_rotates_sessions(self):
        old_session = await main.create_session()

        response = await self._change()
        result = json.loads(response.body.decode("utf-8"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(result["username"], "new-admin")
        self.assertEqual(main.AUTH["username"], "new-admin")
        self.assertEqual(main.AUTH["password_hash"], main.hash_password("NewPassword456"))
        self.assertFalse(await main.is_valid_session(old_session))

        cookie = response.headers["set-cookie"]
        fresh_token = cookie.split("gateway_session=", 1)[1].split(";", 1)[0]
        self.assertTrue(await main.is_valid_session(fresh_token))
        self.save_mock.assert_awaited_once()

    async def test_password_only_legacy_endpoint_is_retired(self):
        with self.assertRaises(HTTPException) as raised:
            await main.api_change_password_legacy(
                make_request({"current_password": "OldPassword123", "new_password": "WeakPassword"}),
                "authenticated-session",
            )
        self.assertEqual(raised.exception.status_code, 410)
        self.assertEqual(main.AUTH["password_hash"], main.hash_password("OldPassword123"))

    async def test_wrong_current_username_is_rejected(self):
        with self.assertRaises(HTTPException) as raised:
            await self._change(current_username="not-the-admin")
        self.assertEqual(raised.exception.status_code, 400)
        self.assertEqual(raised.exception.detail, "Current username is incorrect")
        self.assertEqual(main.AUTH["username"], "old-admin")

    async def test_wrong_current_password_is_rejected(self):
        with self.assertRaises(HTTPException) as raised:
            await self._change(current_password="WrongPassword123")
        self.assertEqual(raised.exception.status_code, 400)
        self.assertEqual(raised.exception.detail, "Current password is incorrect")
        self.assertEqual(main.AUTH["username"], "old-admin")

    async def test_new_username_is_required_and_validated(self):
        with self.assertRaises(HTTPException) as missing:
            await self._change(new_username="")
        self.assertEqual(missing.exception.status_code, 400)

        with self.assertRaises(HTTPException) as invalid:
            await self._change(new_username="bad username")
        self.assertEqual(invalid.exception.status_code, 400)

    async def test_new_password_requires_eight_characters_letter_and_number(self):
        for password in ("Short1", "OnlyLetters", "123456789"):
            with self.subTest(password=password):
                with self.assertRaises(HTTPException) as raised:
                    await self._change(new_password=password)
                self.assertEqual(raised.exception.status_code, 400)

    async def test_new_password_is_required(self):
        with self.assertRaises(HTTPException) as raised:
            await self._change(new_password="")
        self.assertEqual(raised.exception.status_code, 400)
        self.assertEqual(main.AUTH["password_hash"], main.hash_password("OldPassword123"))


if __name__ == "__main__":
    unittest.main()
