"""End-to-end smoke test for VLESS over the private Xray WebSocket inbound."""

import asyncio
import socket
import uuid

import websockets


USER_ID = "b831381d-6324-4d53-ad4f-8cda48b30811"
PAYLOAD = b"omidiran-xray-e2e-payload"


async def main():
    echo_accepted = asyncio.Event()
    echo_received = asyncio.Event()

    async def echo_handler(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        echo_accepted.set()
        try:
            while True:
                data = await reader.read(4096)
                if not data:
                    break
                print("TCP_ECHO_RECEIVED", repr(data), flush=True)
                writer.write(data)
                await writer.drain()
                echo_received.set()
        finally:
            writer.close()
            await writer.wait_closed()

    server = await asyncio.start_server(echo_handler, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    address = socket.inet_aton("127.0.0.1")

    # VLESS request: version + binary UUID + addon length + TCP command + port + IPv4.
    header = (
        b"\x00"
        + uuid.UUID(USER_ID).bytes
        + b"\x00"
        + b"\x01"
        + port.to_bytes(2, "big")
        + b"\x01"
        + address
    )

    received = bytearray()
    try:
        async with websockets.connect(
            "ws://127.0.0.1:10001/vless",
            open_timeout=5,
            close_timeout=3,
            max_size=None,
        ) as client:
            await client.send(header + PAYLOAD)

            try:
                await asyncio.wait_for(echo_accepted.wait(), timeout=5)
            except asyncio.TimeoutError as exc:
                raise AssertionError(
                    "Xray did not open the requested TCP destination; "
                    "the VLESS request was not dispatched."
                ) from exc

            try:
                await asyncio.wait_for(echo_received.wait(), timeout=5)
            except asyncio.TimeoutError as exc:
                raise AssertionError(
                    "TCP echo accepted the connection but received no payload."
                ) from exc

            for _ in range(10):
                try:
                    frame = await asyncio.wait_for(client.recv(), timeout=2)
                except asyncio.TimeoutError:
                    break
                if isinstance(frame, str):
                    frame = frame.encode("utf-8")
                received.extend(frame)
                if PAYLOAD in received:
                    break
    finally:
        server.close()
        await server.wait_closed()

    if PAYLOAD not in received:
        raise AssertionError(
            "TCP echo received the payload, but it did not return through Xray; "
            + repr(bytes(received[:128]))
        )
    print("PASS: VLESS WebSocket -> Xray -> TCP echo -> Xray -> WebSocket")


if __name__ == "__main__":
    asyncio.run(main())
