"""The project examples/tests checks the nodes end to end: every check of its flows must pass.

Each check is a small flow that runs once at deploy: an inject, the node(s) under test, a Function
comparing the result with what is expected (status "as expected" when it matches) and a Light on the
"Tests" dashboard page; the tab Summary counts them. Open the project to see them:
`bluenode run ../examples/tests` (with an MQTT broker on localhost:1883 for the tab MQTT).

The project is generated: edit backend/scripts/node_tests/cases.py, then run
`uv run python scripts/node_tests/build.py`.

Here the project is served for real (HTTP request and WebSocket nodes call endpoints of the same
server), files go to a temporary folder, and a tiny in-memory MQTT broker stands in for Mosquitto.
"""

from __future__ import annotations

import asyncio
import contextlib
import shutil
import socket
from pathlib import Path

import pytest
import uvicorn

from bluenode.registry import default_registry
from bluenode.server import create_app

PROJECT = Path(__file__).resolve().parents[2] / "examples" / "tests"
TIMEOUT = 20.0  # seconds; the slowest checks wait about 2 s


def _can_ping() -> bool:
    """Ping uses unprivileged ICMP sockets: some machines (containers, CI) do not allow them."""
    try:
        socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_ICMP).close()
    except OSError:
        return False
    return True


# ------------------------------------------------------------------ a tiny MQTT broker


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

    async def start(self) -> None:
        self.server = await asyncio.start_server(self._client, "127.0.0.1", 0)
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


def test_mini_broker_topic_matching() -> None:
    assert _matches("a/+/c", "a/b/c") and not _matches("a/+/c", "a/b/d")
    assert _matches("a/#", "a/b/c") and _matches("a/b", "a/b")
    assert not _matches("a/b", "a/b/c") and not _matches("a/b/c", "a/b")


# ------------------------------------------------------------------ the test


async def test_every_check_of_the_test_project_passes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    project = tmp_path / "tests"
    shutil.copytree(PROJECT, project)  # the app saves the project: keep the repository's copy as it is
    broker = MiniBroker()
    await broker.start()
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    sock.listen(64)  # requests sent before uvicorn accepts wait in the backlog
    monkeypatch.setenv("BLUENODE_PORT", str(sock.getsockname()[1]))
    monkeypatch.setenv("BLUENODE_TEST_DIR", str(tmp_path / "files"))
    monkeypatch.setenv("MQTT_TEST_BROKER", f"127.0.0.1:{broker.port}")

    app = create_app(project, registry=default_registry())
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning", lifespan="on"))
    serving = asyncio.create_task(server.serve(sockets=[sock]))
    try:
        while not server.started:
            assert not serving.done(), serving.exception()
            await asyncio.sleep(0.05)
        rt = app.state.runtime
        checks = sorted(n.id for n in rt.nodes.values() if n.type == "function" and n.id.endswith("-check"))
        skipped = [] if _can_ping() else [c for c in checks if c.startswith("ping-")]
        checks = [c for c in checks if c not in skipped]
        assert len(checks) >= 150, checks

        def ok(c: str) -> bool:
            return (rt.statuses.get(c) or {}).get("text") == "as expected"

        loop = asyncio.get_running_loop()
        deadline = loop.time() + TIMEOUT
        while loop.time() < deadline and not all(ok(c) for c in checks):
            await asyncio.sleep(0.1)
        failed = {c: rt.statuses.get(c) for c in checks if not ok(c)}
        assert not failed, "checks not as expected:\n" + "\n".join(f"  {c}: {s}" for c, s in failed.items())
        if not skipped:  # the Summary tab counted every check through the link channel
            await asyncio.sleep(0.3)
            assert (rt.statuses.get("summary-count") or {}).get("color") == "green", rt.statuses.get("summary-count")
    finally:
        server.should_exit = True
        await serving
        await broker.stop()
