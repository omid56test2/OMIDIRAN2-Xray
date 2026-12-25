import asyncio
import unittest

from websocket_guard import ClientWebSocketGuard


class FakeWebSocket:
    def __init__(self):
        self.events = []
        self.send_started = asyncio.Event()
        self.allow_send = asyncio.Event()
        self.close_calls = 0
        self.fail_send = None

    async def send_bytes(self, payload):
        self.events.append(("send-start", payload))
        self.send_started.set()
        if self.fail_send is not None:
            raise self.fail_send
        await self.allow_send.wait()
        self.events.append(("send-end", payload))

    async def close(self, code, reason):
        self.close_calls += 1
        self.events.append(("close", code, reason))


class ClientWebSocketGuardTests(unittest.IsolatedAsyncioTestCase):
    async def test_close_waits_for_inflight_send_and_blocks_later_sends(self):
        websocket = FakeWebSocket()
        guard = ClientWebSocketGuard(websocket)

        send_task = asyncio.create_task(guard.send_bytes(b"payload"))
        await websocket.send_started.wait()
        close_task = asyncio.create_task(guard.close(1008, "quota reached"))

        await asyncio.sleep(0)
        self.assertEqual([event[0] for event in websocket.events], ["send-start"])
        self.assertEqual(websocket.close_calls, 0)

        websocket.allow_send.set()
        self.assertTrue(await send_task)
        await close_task

        self.assertEqual(
            [event[0] for event in websocket.events],
            ["send-start", "send-end", "close"],
        )
        self.assertEqual(websocket.close_calls, 1)
        self.assertFalse(await guard.send_bytes(b"late"))
        self.assertEqual(websocket.close_calls, 1)

    async def test_asgi_send_after_close_error_is_treated_as_closed_peer(self):
        websocket = FakeWebSocket()
        websocket.fail_send = RuntimeError(
            "Unexpected ASGI message 'websocket.send', "
            "after sending 'websocket.close'."
        )
        guard = ClientWebSocketGuard(websocket)

        self.assertFalse(await guard.send_bytes(b"payload"))
        await guard.close(1011, "cleanup")

        self.assertEqual(websocket.close_calls, 0)
        self.assertFalse(await guard.send_bytes(b"late"))


if __name__ == "__main__":
    unittest.main()
