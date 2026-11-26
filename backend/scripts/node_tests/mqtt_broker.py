"""A tiny in-memory MQTT broker for the test project (the pytest, and run.py when no broker runs)."""

from __future__ import annotations

import asyncio
import contextlib


def _matches(pattern: str, topic: str) -> bool:
    p, t = pattern.split("/"), topic.split("/")
    for i, level in enumerate(p):
        if level == "#":
            return True
        if i >= len(t) or level not in ("+", t[i]):
            return False
    return len(p) == len(t)


def _length(n: int) -> bytes:
    out = bytearray()
    while True:
        n, digit = divmod(n, 128)
        out.append(digit | (0x80 if n else 0))
        if not n:
            return bytes(out)


class MiniBroker:
    """MQTT 3.1.1, delivered at QoS 0, no retained messages, no auth: enough for MQTT out → MQTT in."""

    def __init__(self) -> None:
        self.subs: dict[asyncio.StreamWriter, set[str]] = {}
        self.server: asyncio.Server | None = None
        self.port = 0

    async def start(self, port: int = 0) -> None:
        """Listen on 127.0.0.1:`port` (0: any free port, see `self.port`)."""
        self.server = await asyncio.start_server(self._client, "127.0.0.1", port)
        self.port = self.server.sockets[0].getsockname()[1]

    async def stop(self) -> None:
        assert self.server
        self.server.close()
        for w in list(self.subs):
            w.close()
        with contextlib.suppress(Exception):
            await asyncio.wait_for(self.server.wait_closed(), 2)

    async def _client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self.subs[writer] = set()
        try:
            while True:
                head = (await reader.readexactly(1))[0]
                n, shift = 0, 0
                while True:
                    b = (await reader.readexactly(1))[0]
                    n |= (b & 0x7F) << shift
                    shift += 7
                    if not b & 0x80:
                        break
                body = await reader.readexactly(n)
                kind = head >> 4
                if kind == 1:  # CONNECT
                    writer.write(b"\x20\x02\x00\x00")
                elif kind == 3:  # PUBLISH
                    size = int.from_bytes(body[:2])
                    topic = body[2 : 2 + size].decode()
                    rest = body[2 + size :]
                    if (head >> 1) & 3:  # QoS 1 or 2: acknowledge (QoS 1 style), deliver at QoS 0
                        writer.write(b"\x40\x02" + rest[:2])
                        rest = rest[2:]
                    packet = len(topic.encode()).to_bytes(2) + topic.encode() + rest
                    for w, patterns in self.subs.items():
                        if any(_matches(p, topic) for p in patterns):
                            w.write(b"\x30" + _length(len(packet)) + packet)
                elif kind == 8:  # SUBSCRIBE
                    pid, i, granted = body[:2], 2, b""
                    while i < len(body):
                        size = int.from_bytes(body[i : i + 2])
                        self.subs[writer].add(body[i + 2 : i + 2 + size].decode())
                        i += 2 + size + 1
                        granted += b"\x00"
                    writer.write(b"\x90" + _length(2 + len(granted)) + pid + granted)
                elif kind == 10:  # UNSUBSCRIBE
                    pid, i = body[:2], 2
                    while i < len(body):
                        size = int.from_bytes(body[i : i + 2])
                        self.subs[writer].discard(body[i + 2 : i + 2 + size].decode())
                        i += 2 + size
                    writer.write(b"\xb0\x02" + pid)
                elif kind == 12:  # PINGREQ
                    writer.write(b"\xd0\x00")
                elif kind == 14:  # DISCONNECT
                    break
                await writer.drain()
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        finally:
            self.subs.pop(writer, None)
            writer.close()
