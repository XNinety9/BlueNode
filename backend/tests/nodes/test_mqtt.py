"""Tests for the MQTT nodes (bluenode.nodes.mqtt): MqttIn, MqttOut, BrokerConnection, BrokerPool.

No broker is ever contacted: `aiomqtt.Client` is replaced by `FakeBroker`, an in-memory
stand-in that records subscribe/unsubscribe/publish calls and feeds incoming messages
from an asyncio queue. `RECONNECT_DELAY` is shortened to 0.01 s.

Sections follow the checklist in tests/README.md:
1 metadata & schema, 2 config validation, 3 happy path per mode, 4 input edge cases,
5 message preservation, 6 errors, 7 status, 8 lifecycle, 9 timing (reconnect/backlog),
10 integration through a real Runtime.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from typing import Any

import aiomqtt
import pytest
from pydantic import ValidationError

from bluenode.nodes import mqtt as mqtt_mod
from bluenode.nodes.mqtt import BACKLOG, BROKERS, MqttIn, MqttOut
from bluenode.registry import default_registry
from bluenode.runtime import FlowDef, NodeDef, Runtime
from bluenode.testing import NodeHarness

REG = default_registry()


# ----------------------------------------------------------------- fake broker


class FakeBroker:
    """In-memory replacement for aiomqtt.Client. Never touches the network."""

    def __init__(self) -> None:
        self.up = True  # when False, every connection attempt fails
        self.error_on_connect: BaseException = aiomqtt.MqttError("connection refused")
        self.endpoints: list[tuple[str, int]] = []  # one entry per Client() constructed
        self.current: FakeClient | None = None  # the session currently connected
        self.subscribed: list[tuple[str, int]] = []
        self.unsubscribed: list[str] = []
        self.published: list[tuple[str, Any, int, bool]] = []
        self.closed = 0  # sessions that were properly exited
        self.on_publish: Callable[[], Any] | None = None  # one-shot hook run after a publish is recorded

    def factory(self, host: str, port: int, **kwargs: Any) -> FakeClient:
        self.endpoints.append((host, port))
        return FakeClient(self)

    def deliver(self, topic: str, payload: bytes, qos: int = 0, retain: bool = False) -> None:
        """Push an incoming message into the currently connected session."""
        assert self.current is not None, "not connected"
        self.current.inbox.put_nowait(aiomqtt.Message(topic, payload, qos, retain, 1, None))

    def drop(self, exc: BaseException | None = None) -> None:
        """Simulate the connection being lost."""
        assert self.current is not None, "not connected"
        self.current.inbox.put_nowait(exc or aiomqtt.MqttError("connection lost"))


class FakeClient:
    def __init__(self, broker: FakeBroker) -> None:
        self.broker = broker
        self.inbox: asyncio.Queue[aiomqtt.Message | BaseException] = asyncio.Queue()

    async def __aenter__(self) -> FakeClient:
        if not self.broker.up:
            raise self.broker.error_on_connect
        self.broker.current = self
        return self

    async def __aexit__(self, *exc_info: Any) -> bool:
        self.broker.closed += 1
        if self.broker.current is self:
            self.broker.current = None
        return False

    async def subscribe(self, topic: str, qos: int = 0, *args: Any, **kwargs: Any) -> tuple[int, ...]:
        self.broker.subscribed.append((topic, qos))
        return (0,)

    async def unsubscribe(self, topic: str, *args: Any, **kwargs: Any) -> None:
        self.broker.unsubscribed.append(topic)

    async def publish(self, topic: str, payload: Any = None, qos: int = 0, retain: bool = False, *a: Any, **kw: Any) -> None:
        self.broker.published.append((topic, payload, qos, retain))
        hook, self.broker.on_publish = self.broker.on_publish, None
        if hook is not None:
            await hook()

    @property
    def messages(self):  # noqa: ANN201 - async generator like aiomqtt's
        return self._iter()

    async def _iter(self):  # noqa: ANN202
        while True:
            item = await self.inbox.get()
            if isinstance(item, BaseException):
                raise item
            yield item


# ----------------------------------------------------------------- helpers


class MqttHarness(NodeHarness):
    """NodeHarness that also provides the `services` table the broker pool lives in."""

    def __init__(self, cls: type, config: dict[str, Any] | None = None, services: dict[str, Any] | None = None,
                 node_id: str = "n1") -> None:
        super().__init__(cls, config, node_id)  # type: ignore[arg-type]
        self.rt.services = {} if services is None else services
        self.stopped = False

    async def start(self) -> None:
        self.stopped = False
        await super().start()

    async def stop(self) -> None:
        if not self.stopped:
            self.stopped = True
            await super().stop()


class Env:
    def __init__(self, broker: FakeBroker) -> None:
        self.broker = broker
        self.nodes: list[MqttHarness] = []

    def node(self, cls: type, config: dict[str, Any] | None = None, services: dict[str, Any] | None = None,
             node_id: str = "n1") -> MqttHarness:
        h = MqttHarness(cls, config, services, node_id)
        self.nodes.append(h)
        return h


@pytest.fixture
async def env(monkeypatch):
    broker = FakeBroker()
    monkeypatch.setattr(mqtt_mod.aiomqtt, "Client", broker.factory)
    monkeypatch.setattr(mqtt_mod, "RECONNECT_DELAY", 0.01)
    e = Env(broker)
    yield e
    for h in e.nodes:
        await h.stop()


@pytest.fixture
async def rt():
    runtime = Runtime(REG)
    yield runtime
    await runtime.stop()


async def until(pred: Callable[[], Any], timeout: float = 0.5) -> None:
    """Poll `pred` until true. Returns at once when it already holds; only a broken test waits the full timeout."""
    loop = asyncio.get_running_loop()
    end = loop.time() + timeout
    while not pred():
        if loop.time() > end:
            raise AssertionError("condition not reached in time")
        await asyncio.sleep(0.001)


def connected(h: MqttHarness) -> bool:
    return h.status is not None and h.status["color"] == "green"


def track_status(h: MqttHarness) -> list[tuple[str, str]]:
    """Record every (color, text) status the node sets, in order."""
    history: list[tuple[str, str]] = []
    original = h.rt.set_status

    def spy(node_id: str, status: dict[str, str] | None) -> None:
        if status is not None:
            history.append((status["color"], status["text"]))
        original(node_id, status)

    h.rt.set_status = spy  # type: ignore[method-assign]
    return history


def collapse(seq: list) -> list:
    out: list = []
    for item in seq:
        if not out or out[-1] != item:
            out.append(item)
    return out


async def feed_in(env: Env, config: dict[str, Any], payload: bytes, topic: str = "home/kitchen/temperature") -> MqttHarness:
    """Start an MqttIn with `config`, deliver one message, wait for its outcome (output or error)."""
    h = env.node(MqttIn, {"topic": "home/+/temperature", **config})
    await h.start()
    await until(lambda: env.broker.current is not None)
    env.broker.deliver(topic, payload)
    await until(lambda: bool(h.sent) or bool(h.rt.errors))
    return h


def only_sent(h: MqttHarness) -> tuple[int, dict[str, Any]]:
    assert len(h.sent) == 1, h.sent
    return h.sent[0]


# ------------------------------------------------ 1. metadata & schema


def test_mqtt_in_describe() -> None:
    d = MqttIn.describe()
    assert (d["type"], d["label"], d["category"]) == ("mqtt-in", "MQTT in", "network")
    assert (d["inputs"], d["outputs"], d["widget"]) == (0, 1, None)
    assert d["config"] == MqttIn.Config.model_json_schema()


def test_mqtt_out_describe() -> None:
    d = MqttOut.describe()
    assert (d["type"], d["label"], d["category"]) == ("mqtt-out", "MQTT out", "network")
    assert (d["inputs"], d["outputs"]) == (1, 0)


@pytest.mark.parametrize("cls", [MqttIn, MqttOut])
def test_every_schema_field_has_a_title_and_a_default(cls) -> None:
    props = cls.Config.model_json_schema()["properties"]
    assert "name" in props
    for field, prop in props.items():
        assert prop.get("title"), f"{field} has no title"
        assert "default" in prop, f"{field} has no default"


def test_broker_field_defaults_to_localhost_and_lists_examples() -> None:
    prop = MqttIn.Config.model_json_schema()["properties"]["broker"]
    assert prop["default"] == "localhost:1883"
    assert prop["examples"] == BROKERS


@pytest.mark.parametrize("cls", [MqttIn, MqttOut])
def test_default_config_is_valid(cls) -> None:
    assert cls.Config().name == ""


def test_mqtt_in_defaults() -> None:
    cfg = MqttIn.Config()
    assert (cfg.topic, cfg.qos, cfg.output) == ("home/+/temperature", 0, "auto")


# ------------------------------------------------ 2. config validation


@pytest.mark.parametrize("qos", [-1, 3, 1.5])
def test_qos_out_of_bounds_is_rejected(qos) -> None:
    with pytest.raises(ValidationError):
        MqttIn.Config(qos=qos)
    with pytest.raises(ValidationError):
        MqttOut.Config(qos=qos)


@pytest.mark.parametrize("qos", [0, 1, 2])
def test_qos_bounds_are_accepted(qos) -> None:
    assert MqttIn.Config(qos=qos).qos == qos
    assert MqttOut.Config(qos=qos).qos == qos


@pytest.mark.parametrize("mode", ["xml", "AUTO", ""])
def test_unknown_output_mode_is_rejected(mode) -> None:
    with pytest.raises(ValidationError):
        MqttIn.Config(output=mode)


@pytest.mark.parametrize("mode", ["auto", "string", "json", "bytes"])
def test_every_output_mode_is_accepted(mode) -> None:
    assert MqttIn.Config(output=mode).output == mode


def test_retain_must_be_a_boolean() -> None:
    with pytest.raises(ValidationError):
        MqttOut.Config(retain=["yes"])


def test_broker_port_must_be_a_number() -> None:
    with pytest.raises(ValidationError):
        MqttIn.Config(broker="localhost:abc")


def test_empty_subscription_topic_is_rejected() -> None:
    with pytest.raises(ValidationError):
        MqttIn.Config(topic="")


# ------------------------------------------------ 3. happy path, every mode


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (b'{"t": 21.5}', {"t": 21.5}),
        (b"21.5", 21.5),
        (b"true", True),
        (b'"quoted"', "quoted"),
        (b"[1, 2]", [1, 2]),
        (b"plain text", "plain text"),
        (b"", ""),  # empty payload (e.g. clearing a retained message) stays an empty string
    ],
)
async def test_auto_mode_parses_json_and_falls_back_to_text(env: Env, raw: bytes, expected: Any) -> None:
    h = await feed_in(env, {"output": "auto"}, raw)
    out, msg = only_sent(h)
    assert out == 0
    assert msg["payload"] == expected


async def test_auto_mode_keeps_non_utf8_payloads_as_bytes(env: Env) -> None:
    h = await feed_in(env, {"output": "auto"}, b"\xff\xfe\x00")
    assert only_sent(h)[1]["payload"] == b"\xff\xfe\x00"


async def test_string_mode_never_parses_json(env: Env) -> None:
    h = await feed_in(env, {"output": "string"}, b'{"t": 1}')
    assert only_sent(h)[1]["payload"] == '{"t": 1}'


async def test_string_mode_decodes_unicode(env: Env) -> None:
    h = await feed_in(env, {"output": "string"}, "température 21°C ☃".encode())
    assert only_sent(h)[1]["payload"] == "température 21°C ☃"


async def test_bytes_mode_returns_raw_bytes_even_for_json(env: Env) -> None:
    h = await feed_in(env, {"output": "bytes"}, b'{"t": 1}')
    assert only_sent(h)[1]["payload"] == b'{"t": 1}'


async def test_json_mode_parses_valid_json(env: Env) -> None:
    h = await feed_in(env, {"output": "json"}, b'{"t": [1, 2]}')
    assert only_sent(h)[1]["payload"] == {"t": [1, 2]}


async def test_json_mode_with_invalid_json_reports_error_and_sends_nothing(env: Env) -> None:
    h = await feed_in(env, {"output": "json"}, b"{not json")
    assert h.sent == []
    assert len(h.rt.errors) == 1
    _, exc, msg = h.rt.errors[0]
    assert isinstance(exc, ValueError)
    assert msg is None


async def test_json_mode_rejects_non_utf8_payload(env: Env) -> None:
    h = await feed_in(env, {"output": "json"}, b"\xff\xfe\x00")
    assert h.sent == []
    assert len(h.rt.errors) == 1


async def test_auto_mode_is_the_default_output(env: Env) -> None:
    h = await feed_in(env, {}, b"42")
    assert only_sent(h)[1]["payload"] == 42


# ------------------------------------------------ 3b. subscriptions & wildcard matching


@pytest.mark.parametrize(
    ("filter_", "topic", "sentinel", "delivered"),
    [
        ("home/+/temperature", "home/kitchen/temperature", "home/a/temperature", True),
        ("home/+/temperature", "home/a/b/temperature", "home/a/temperature", False),
        ("home/+/temperature", "home/kitchen/humidity", "home/a/temperature", False),
        ("home/#", "home/kitchen/temperature", "home/a", True),
        ("home/#", "home", "home/a", True),
        ("home/#", "office/x", "home/a", False),
        ("#", "anything/at/all", "x", True),
        ("sensor/1", "sensor/1", "sensor/1", True),
        ("sensor/1", "sensor/10", "sensor/1", False),
        ("sensor/+", "sensor", "sensor/1", False),
    ],
)
async def test_topic_filter_matching(env: Env, filter_, topic, sentinel, delivered) -> None:
    h = env.node(MqttIn, {"topic": filter_})
    await h.start()
    await until(lambda: env.broker.current is not None)
    # The probe and a sentinel that is known to match are delivered back to back. Messages are
    # handled in order, so when the sentinel arrives the probe has already been handled (or dropped).
    env.broker.deliver(topic, b"probe")
    env.broker.deliver(sentinel, b"sentinel")
    await until(lambda: any(m["payload"] == "sentinel" for _, m in h.sent))
    got = [m["payload"] for _, m in h.sent]
    assert got == (["probe", "sentinel"] if delivered else ["sentinel"])


async def test_subscribes_with_configured_topic_and_qos(env: Env) -> None:
    h = env.node(MqttIn, {"topic": "a/b", "qos": 2})
    await h.start()
    await until(lambda: env.broker.subscribed)
    assert env.broker.subscribed == [("a/b", 2)]


async def test_subscriptions_are_restored_after_reconnect(env: Env) -> None:
    env.broker.up = False
    h = env.node(MqttIn, {"topic": "a/b"})
    await h.start()
    await until(lambda: h.status is not None and h.status["color"] == "red")
    assert env.broker.subscribed == []
    env.broker.up = True
    await until(lambda: env.broker.subscribed == [("a/b", 0)])
    await until(lambda: env.broker.current is not None)
    env.broker.deliver("a/b", b"after reconnect")
    await until(lambda: h.sent)
    assert only_sent(h)[1]["payload"] == "after reconnect"


async def test_incoming_message_carries_topic_qos_retain_and_msgid(env: Env) -> None:
    h = env.node(MqttIn, {"topic": "home/+/temperature"})
    await h.start()
    await until(lambda: env.broker.current is not None)
    env.broker.deliver("home/hall/temperature", b"19", qos=1, retain=True)
    await until(lambda: h.sent)
    out, msg = only_sent(h)
    assert out == 0
    assert msg["topic"] == "home/hall/temperature"
    assert msg["qos"] == 1
    assert msg["retain"] is True
    assert len(msg["_msgid"]) == 8


# ------------------------------------------------ 4. input edge cases (outgoing side)


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        ({"a": 1, "b": [1, 2]}, '{"a": 1, "b": [1, 2]}'),
        ([1, "x", None], '[1, "x", null]'),
        ({"nested": {"deep": [True, None]}}, '{"nested": {"deep": [true, null]}}'),
        (b"\x00\x01\xff", b"\x00\x01\xff"),
        ("hello", "hello"),
        (42, 42),
        (21.5, 21.5),
        (None, None),
    ],
)
async def test_payload_encoding(env: Env, payload: Any, expected: Any) -> None:
    h = env.node(MqttOut, {"topic": "out/x"})
    await h.start()
    await until(lambda: connected(h))
    await h.input({"payload": payload})
    assert env.broker.published == [("out/x", expected, 0, False)]


async def test_dict_and_list_payloads_are_json_text(env: Env) -> None:
    h = env.node(MqttOut, {"topic": "out/x"})
    await h.start()
    await until(lambda: connected(h))
    await h.input({"payload": {"a": "x"}})
    (_, data, _, _) = env.broker.published[0]
    assert isinstance(data, str)
    assert json.loads(data) == {"a": "x"}


async def test_unicode_text_and_json_round_trip(env: Env) -> None:
    h = env.node(MqttOut, {"topic": "out/x"})
    await h.start()
    await until(lambda: connected(h))
    await h.input({"payload": "température ☃"})
    await h.input({"payload": {"city": "Zürich"}})
    text, dict_json = (p[1] for p in env.broker.published)
    assert text == "température ☃"
    assert json.loads(dict_json) == {"city": "Zürich"}


async def test_dict_containing_bytes_is_published_as_valid_json(env: Env) -> None:
    # used to raise TypeError (found by the fuzzer); bytes become text, or base64 if not UTF-8
    h = env.node(MqttOut, {"topic": "out/x"})
    await h.start()
    await until(lambda: connected(h))
    await h.input({"payload": {"raw": b"\xff\x00", "text": b"hi", "nan": float("nan")}})
    [(topic, data, _, _)] = env.broker.published
    assert json.loads(data) == {"raw": "/wA=", "text": "hi", "nan": None}


async def test_bool_payload_is_published_as_json_true(env: Env) -> None:
    h = env.node(MqttOut, {"topic": "out/x"})
    await h.start()
    await until(lambda: connected(h))
    await h.input({"payload": True})
    assert env.broker.published == [("out/x", "true", 0, False)]


# ------------------------------------------------ 5. message preservation


async def test_config_topic_wins_over_msg_topic(env: Env) -> None:
    h = env.node(MqttOut, {"topic": "a/b"})
    await h.start()
    await until(lambda: connected(h))
    await h.input({"topic": "c/d", "payload": "x"})
    assert env.broker.published[0][0] == "a/b"


async def test_msg_topic_is_used_when_config_topic_is_empty(env: Env) -> None:
    h = env.node(MqttOut)
    await h.start()
    await until(lambda: connected(h))
    await h.input({"topic": "sensors/x", "payload": "x"})
    assert env.broker.published[0][0] == "sensors/x"


async def test_qos_and_retain_come_from_config(env: Env) -> None:
    h = env.node(MqttOut, {"topic": "t", "qos": 2, "retain": True})
    await h.start()
    await until(lambda: connected(h))
    await h.input({"payload": "x"})
    assert env.broker.published == [("t", "x", 2, True)]


async def test_out_node_sends_nothing_and_leaves_the_message_untouched(env: Env) -> None:
    h = env.node(MqttOut, {"topic": "t"})
    await h.start()
    await until(lambda: connected(h))
    msg = {"_msgid": "m1", "topic": "x", "payload": {"a": 1}, "extra": "keep"}
    before = dict(msg)
    await h.input(msg)
    assert h.sent == []
    assert msg == before


# ------------------------------------------------ 6. errors


async def test_missing_topic_raises_clear_error(env: Env) -> None:
    h = env.node(MqttOut)
    await h.start()
    await until(lambda: connected(h))
    with pytest.raises(ValueError, match="no topic: set it in the node or in msg.topic"):
        await h.input({"payload": "x"})
    assert env.broker.published == []


async def test_empty_msg_topic_counts_as_missing(env: Env) -> None:
    h = env.node(MqttOut)
    await h.start()
    await until(lambda: connected(h))
    with pytest.raises(ValueError, match="no topic"):
        await h.input({"topic": "", "payload": "x"})
    with pytest.raises(ValueError, match="no topic"):
        await h.input({"topic": None, "payload": "x"})


async def test_invalid_json_on_incoming_is_reported_not_emitted(env: Env) -> None:
    h = await feed_in(env, {"output": "json"}, b"<xml/>")
    assert h.sent == []
    assert isinstance(h.rt.errors[0][1], ValueError)


# ------------------------------------------------ 7. status


async def test_mqtt_in_status_follows_the_connection_lifecycle(env: Env) -> None:
    h = env.node(MqttIn, {"topic": "a/b"})
    history = track_status(h)
    await h.start()
    await until(lambda: history and history[-1] == ("green", "connected"))
    env.broker.drop()
    await until(lambda: ("red", "disconnected") in history)
    await until(lambda: history[-1] == ("green", "connected"))
    assert collapse(history) == [
        ("yellow", "connecting…"),
        ("green", "connected"),
        ("red", "disconnected"),
        ("yellow", "connecting…"),
        ("green", "connected"),
    ]


@pytest.mark.parametrize(
    "error",
    [aiomqtt.MqttError("connection refused"), OSError("No route to host")],
    ids=["mqtt-error", "os-error"],
)
async def test_unreachable_broker_shows_red_and_keeps_retrying(env: Env, error: BaseException) -> None:
    env.broker.up = False
    env.broker.error_on_connect = error
    h = env.node(MqttIn)
    history = track_status(h)
    await h.start()
    await until(lambda: len(env.broker.endpoints) >= 3)
    assert ("red", "disconnected") in history
    assert all(color != "green" for color, _ in history)
    assert env.broker.subscribed == []


async def test_mqtt_out_status_is_green_when_sent(env: Env) -> None:
    h = env.node(MqttOut, {"topic": "t"})
    await h.start()
    await until(lambda: connected(h))
    await h.input({"payload": "hello"})
    assert h.status == {"color": "green", "text": "sent hello"}


async def test_mqtt_out_status_truncates_long_payloads(env: Env) -> None:
    h = env.node(MqttOut, {"topic": "t"})
    await h.start()
    await until(lambda: connected(h))
    await h.input({"payload": "x" * 100})
    assert h.status == {"color": "green", "text": "sent " + "x" * 24}


async def test_mqtt_out_status_shows_queue_size_while_disconnected(env: Env) -> None:
    env.broker.up = False
    h = env.node(MqttOut, {"topic": "t"})
    await h.start()
    await until(lambda: h.status is not None and h.status["color"] == "red")
    await h.input({"payload": "a"})
    assert h.status == {"color": "red", "text": "disconnected — 1 queued"}
    await h.input({"payload": "b"})
    assert h.status == {"color": "red", "text": "disconnected — 2 queued"}


# ------------------------------------------------ 8. lifecycle


async def test_unsubscribes_from_topic_on_stop(env: Env) -> None:
    h = env.node(MqttIn, {"topic": "a/b"})
    await h.start()
    await until(lambda: env.broker.subscribed)
    await h.stop()
    assert env.broker.unsubscribed == ["a/b"]
    assert env.broker.current is None  # last user gone: session closed too


async def test_shared_topic_is_unsubscribed_only_when_last_listener_stops(env: Env) -> None:
    svc: dict[str, Any] = {}
    a = env.node(MqttIn, {"topic": "a/b"}, services=svc, node_id="a")
    b = env.node(MqttIn, {"topic": "a/b"}, services=svc, node_id="b")
    await a.start()
    await b.start()
    await until(lambda: len(env.broker.subscribed) >= 1)
    await a.stop()
    assert env.broker.unsubscribed == []
    await b.stop()
    assert env.broker.unsubscribed == ["a/b"]


async def test_stopped_node_gets_no_more_status_updates(env: Env) -> None:
    svc: dict[str, Any] = {}
    a = env.node(MqttIn, {"topic": "a/b"}, services=svc, node_id="a")
    b = env.node(MqttIn, {"topic": "a/b"}, services=svc, node_id="b")
    a_history = track_status(a)
    b_history = track_status(b)
    await a.start()
    await b.start()
    await until(lambda: ("green", "connected") in b_history)
    await a.stop()
    seen = len(a_history)
    env.broker.drop()  # b sees the loss, a (stopped) must not
    await until(lambda: ("red", "disconnected") in b_history)
    assert len(a_history) == seen


async def test_start_stop_start_resubscribes_and_works(env: Env) -> None:
    h = env.node(MqttIn, {"topic": "a/b"})
    await h.start()
    await until(lambda: env.broker.subscribed)
    await h.stop()
    assert env.broker.current is None
    await h.start()
    await until(lambda: len(env.broker.subscribed) == 2)
    await until(lambda: env.broker.current is not None)
    env.broker.deliver("a/b", b"again")
    await until(lambda: h.sent)
    assert only_sent(h)[1]["payload"] == "again"


async def test_no_message_is_emitted_after_stop(env: Env) -> None:
    h = env.node(MqttIn, {"topic": "a/b"})
    await h.start()
    await until(lambda: env.broker.current is not None)
    session = env.broker.current
    await h.stop()
    assert env.broker.current is None
    session.inbox.put_nowait(aiomqtt.Message("a/b", b"late", 0, False, 1, None))
    await asyncio.sleep(0.02)  # give any stray task a chance to run
    assert h.sent == []


async def test_stop_releases_the_broker_session_for_mqtt_out(env: Env) -> None:
    h = env.node(MqttOut, {"topic": "t"})
    await h.start()
    await until(lambda: connected(h))
    await h.stop()
    assert env.broker.closed == 1
    assert env.broker.current is None


async def test_stop_clears_the_connection_client_reference(env: Env) -> None:
    h = env.node(MqttOut, {"topic": "t"})
    await h.start()
    await until(lambda: connected(h))
    conn = h.node._conn
    await h.stop()
    assert conn.client is None


async def test_start_stop_start_for_mqtt_out_reconnects(env: Env) -> None:
    h = env.node(MqttOut, {"topic": "t"})
    await h.start()
    await until(lambda: connected(h))
    await h.stop()
    await h.start()
    await until(lambda: connected(h))
    await h.input({"payload": "again"})
    assert env.broker.published == [("t", "again", 0, False)]
    assert len(env.broker.endpoints) == 2


# ------------------------------------------------ 8b. broker pool


async def test_nodes_on_the_same_broker_share_one_connection(env: Env) -> None:
    svc: dict[str, Any] = {}
    a = env.node(MqttIn, {"broker": "b.test:1883", "topic": "x/#"}, services=svc, node_id="a")
    b = env.node(MqttOut, {"broker": "b.test:1883", "topic": "y"}, services=svc, node_id="b")
    await a.start()
    await b.start()
    await until(lambda: connected(a) and connected(b))
    assert env.broker.endpoints == [("b.test", 1883)]
    assert list(svc["mqtt"].conns) == ["b.test:1883"]
    assert svc["mqtt"].conns["b.test:1883"].users == 2


async def test_different_brokers_get_separate_connections(env: Env) -> None:
    svc: dict[str, Any] = {}
    a = env.node(MqttIn, {"broker": "one.test:1883"}, services=svc, node_id="a")
    b = env.node(MqttIn, {"broker": "two.test:1884"}, services=svc, node_id="b")
    await a.start()
    await b.start()
    await until(lambda: len(env.broker.endpoints) == 2)
    assert sorted(env.broker.endpoints) == [("one.test", 1883), ("two.test", 1884)]


async def test_shared_connection_routes_each_message_to_its_listener(env: Env) -> None:
    svc: dict[str, Any] = {}
    a = env.node(MqttIn, {"topic": "room/a/#"}, services=svc, node_id="a")
    b = env.node(MqttIn, {"topic": "room/b/#"}, services=svc, node_id="b")
    await a.start()
    await b.start()
    await until(lambda: len(env.broker.subscribed) == 2)
    env.broker.deliver("room/a/temp", b"one")
    env.broker.deliver("room/b/temp", b"two")
    await until(lambda: a.sent and b.sent)
    assert [m["payload"] for _, m in a.sent] == ["one"]
    assert [m["payload"] for _, m in b.sent] == ["two"]


async def test_connection_closes_only_when_the_last_user_stops(env: Env) -> None:
    svc: dict[str, Any] = {}
    a = env.node(MqttIn, {"topic": "x/#"}, services=svc, node_id="a")
    b = env.node(MqttOut, {"topic": "y"}, services=svc, node_id="b")
    await a.start()
    await b.start()
    await until(lambda: connected(a))
    await a.stop()
    assert env.broker.closed == 0
    assert "localhost:1883" in svc["mqtt"].conns
    assert env.broker.current is not None
    await b.stop()
    assert env.broker.closed == 1
    assert svc["mqtt"].conns == {}
    assert env.broker.current is None


# ------------------------------------------------ 9. timing: reconnect & backlog


async def test_messages_queued_while_disconnected_are_flushed_in_order(env: Env) -> None:
    env.broker.up = False
    h = env.node(MqttOut, {"topic": "out/x"})
    await h.start()
    await until(lambda: h.status is not None and h.status["color"] == "red")
    for i in range(3):
        await h.input({"payload": f"m{i}"})
    assert h.status == {"color": "red", "text": "disconnected — 3 queued"}
    assert env.broker.published == []
    env.broker.up = True
    await until(lambda: len(env.broker.published) == 3)
    assert [p[1] for p in env.broker.published] == ["m0", "m1", "m2"]
    await until(lambda: connected(h))


async def test_backlog_keeps_only_the_newest_messages_up_to_its_maximum(env: Env) -> None:
    env.broker.up = False
    h = env.node(MqttOut, {"topic": "out/x"})
    await h.start()
    await until(lambda: h.status is not None and h.status["color"] == "red")
    total = BACKLOG + 25
    for i in range(total):
        await h.input({"payload": f"m{i}"})
    assert h.status == {"color": "red", "text": f"disconnected — {BACKLOG} queued"}
    env.broker.up = True
    await until(lambda: len(env.broker.published) == BACKLOG)
    assert [p[1] for p in env.broker.published] == [f"m{i}" for i in range(total - BACKLOG, total)]


async def test_new_message_during_flush_keeps_order(env: Env) -> None:
    env.broker.up = False
    h = env.node(MqttOut, {"topic": "out/x"})
    await h.start()
    await until(lambda: h.status is not None and h.status["color"] == "red")
    await h.input({"payload": "m0"})
    await h.input({"payload": "m1"})

    async def live_message() -> None:  # runs inside the first flushed publish
        await h.input({"payload": "live"})

    env.broker.on_publish = live_message
    env.broker.up = True
    await until(lambda: len(env.broker.published) == 3)
    assert [p[1] for p in env.broker.published] == ["m0", "m1", "live"]


async def test_publish_while_connected_is_sent_immediately(env: Env) -> None:
    h = env.node(MqttOut, {"topic": "out/x"})
    await h.start()
    await until(lambda: connected(h))
    await h.input({"payload": "now"})
    assert env.broker.published == [("out/x", "now", 0, False)]


# ------------------------------------------------ 10. integration (real Runtime + debug node)


def flow(*nodes: NodeDef) -> list[FlowDef]:
    return [FlowDef(id="f1", label="Flow 1", nodes=list(nodes))]


def nd(id: str, type: str, wires: list[list[str]] | None = None, **config: Any) -> NodeDef:
    return NodeDef(id=id, type=type, flow_id="f1", config=config, wires=wires or [])


def debug_entries(rt: Runtime) -> list[dict[str, Any]]:
    return [e for e in rt.debug_log if e["kind"] == "debug"]


async def test_mqtt_in_through_wires_reaches_debug_node(env: Env, rt: Runtime) -> None:
    await rt.deploy(
        flow(
            nd("in", "mqtt-in", [["dbg"]], broker="b.test:1883", topic="home/#", output="json"),
            nd("dbg", "debug"),
        )
    )
    await until(lambda: rt.statuses.get("in", {}).get("color") == "green")
    env.broker.deliver("home/kitchen/temp", b'{"t": 21}')
    await until(lambda: debug_entries(rt))
    entry = debug_entries(rt)[0]
    assert entry["value"]["payload"] == {"t": 21}
    assert entry["topic"] == "home/kitchen/temp"


async def test_injected_message_is_published_by_mqtt_out(env: Env, rt: Runtime) -> None:
    await rt.deploy(
        flow(
            nd("inj", "inject", [["out"]], payload='{"on": true}'),
            nd("out", "mqtt-out", broker="b.test:1883", topic="home/lamp", qos=1, retain=True),
        )
    )
    await until(lambda: rt.statuses.get("out", {}).get("color") == "green")
    rt.inject("inj")
    await until(lambda: env.broker.published)
    assert env.broker.published == [("home/lamp", '{"on": true}', 1, True)]


async def test_runtime_shares_one_connection_and_releases_it_on_stop(env: Env, rt: Runtime) -> None:
    await rt.deploy(
        flow(
            nd("in", "mqtt-in", broker="b.test:1883", topic="x/#"),
            nd("out", "mqtt-out", broker="b.test:1883", topic="y"),
        )
    )
    await until(lambda: rt.statuses.get("in", {}).get("color") == "green" and rt.statuses.get("out", {}).get("color") == "green")
    assert env.broker.endpoints == [("b.test", 1883)]
    await rt.stop()
    assert env.broker.closed == 1
    assert rt.services["mqtt"].conns == {}


async def test_removing_mqtt_in_unsubscribes_through_the_runtime(env: Env, rt: Runtime) -> None:
    await rt.deploy(flow(nd("in", "mqtt-in", broker="b.test:1883", topic="home/#")))
    await until(lambda: env.broker.subscribed)
    res = await rt.deploy([])
    assert res.stopped == 1
    assert env.broker.unsubscribed == ["home/#"]
    assert "in" not in rt.statuses


async def test_unreachable_broker_is_shown_in_runtime_status(env: Env, rt: Runtime) -> None:
    env.broker.up = False
    await rt.deploy(flow(nd("out", "mqtt-out", broker="down.test:1883", topic="t")))
    await until(lambda: rt.statuses.get("out", {}).get("color") == "red")
    assert rt.statuses["out"]["text"] == "disconnected"
