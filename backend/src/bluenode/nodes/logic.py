"""Logic nodes: route, change, scale, delay, trigger and filter messages."""

import asyncio
import copy
import json
import math
import re
from collections import deque
from operator import ge, gt, le, lt
from typing import Any, Literal, Self

from pydantic import ConfigDict, Field, model_validator

from bluenode.node import Msg, Node, SendFn, show_if
from bluenode.nodes._props import del_prop, get_prop, has_prop, set_prop

_ORDERING = {">": gt, ">=": ge, "<": lt, "<=": le}
_MISSING = object()


def _to_float(value: Any) -> float | None:
    """A finite number, or None. Booleans are not numbers here."""
    if isinstance(value, bool):
        return None
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _reject_constant(name: str) -> Any:
    raise ValueError(name)


def _parse(text: str) -> Any:
    """Return the JSON value of `text`, or `text` itself when it is not valid JSON.

    NaN/Infinity are not JSON: they stay text.
    """
    try:
        return json.loads(text, parse_constant=_reject_constant)
    except ValueError:
        return text


def _round_half_up(x: float) -> int:
    return math.floor(x + 0.5)


def _compare(prop: Any, operator: str, value: str) -> bool:
    if operator in _ORDERING:
        a, b = _to_float(prop), _to_float(value)
        return a is not None and b is not None and _ORDERING[operator](a, b)
    if operator in ("==", "!="):
        a, b = _to_float(prop), _to_float(value)
        equal = a == b if a is not None and b is not None else str(prop) == value
        return equal if operator == "==" else not equal
    if prop is None:  # nothing to search in
        return False
    if operator == "contains":
        return value in str(prop)
    return re.search(value, str(prop)) is not None


class Switch(Node):
    """Routes messages to output 0 when a rule matches, else to output 1."""

    type = "switch"
    label = "Switch"
    category = "logic"
    icon = "git-fork"
    description = "Routes messages based on rules."
    inputs = 1
    outputs = 2
    output_labels = ["match", "otherwise"]

    class Config(Node.Config):
        model_config = ConfigDict(coerce_numbers_to_str=True)
        property: str = Field(default="msg.payload", title="Property")
        operator: Literal[">", ">=", "<", "<=", "==", "!=", "contains", "regex"] = Field(default=">", title="Rule")
        value: str = Field(default="24", title="Value")
        otherwise: bool = Field(default=True, title='Add "otherwise" output')

        @model_validator(mode="after")
        def _valid_regex(self) -> Self:
            if self.operator == "regex":
                try:
                    re.compile(self.value)
                except re.error as exc:
                    raise ValueError(f"invalid regular expression: {exc}") from exc
            return self

    async def on_message(self, msg: Msg, send: SendFn) -> None:
        if _compare(get_prop(msg, self.config.property), self.config.operator, self.config.value):
            await send(msg)
        elif self.config.otherwise:
            await send(msg, 1)


class Change(Node):
    """Sets, changes (search & replace), moves or deletes message properties."""

    type = "change"
    label = "Change"
    category = "logic"
    icon = "replace"
    description = "Sets, changes, moves or deletes message properties."
    inputs = 1
    outputs = 1

    class Config(Node.Config):
        action: Literal["set", "change", "move", "delete"] = Field(default="set", title="Action")
        property: str = Field(default="msg.payload", title="Property")
        search: str = Field(
            default="",
            title="Search for",
            description="Text replaced by “To” in the property.",
            json_schema_extra=show_if(action="change"),
        )
        to: str = Field(default="", title="To")

    async def on_message(self, msg: Msg, send: SendFn) -> None:
        cfg = self.config
        if cfg.action == "set":
            set_prop(msg, cfg.property, _parse(cfg.to))
        elif cfg.action == "change":
            current = get_prop(msg, cfg.property)
            if isinstance(current, str) and cfg.search:
                set_prop(msg, cfg.property, current.replace(cfg.search, cfg.to))
            elif cfg.search and current is not None and str(current) == cfg.search:
                set_prop(msg, cfg.property, _parse(cfg.to))  # whole-value replacement for non-strings
        elif cfg.action == "move":
            same = cfg.property.removeprefix("msg.") == cfg.to.removeprefix("msg.")
            if has_prop(msg, cfg.property) and not same:
                value = get_prop(msg, cfg.property)
                set_prop(msg, cfg.to, value)  # may raise: the source is still intact
                del_prop(msg, cfg.property)
        else:
            del_prop(msg, cfg.property)
        await send(msg)


class Range(Node):
    """Maps a numeric payload from one range to another."""

    type = "range"
    label = "Range"
    category = "logic"
    icon = "ruler"
    description = "Maps a numeric value from one range to another."
    inputs = 1
    outputs = 1

    class Config(Node.Config):
        from_min: float = Field(default=0.0, title="From min")
        from_max: float = Field(default=1023.0, title="From max")
        to_min: float = Field(default=0.0, title="To min")
        to_max: float = Field(default=100.0, title="To max")
        clamp: bool = Field(default=True, title="Clamp to target range")
        round: bool = Field(default=False, title="Round to integer")

    async def on_message(self, msg: Msg, send: SendFn) -> None:
        cfg = self.config
        x = _to_float(msg.get("payload"))
        if x is None:
            raise ValueError(f"payload is not a number: {msg.get('payload')!r}")
        if cfg.from_max == cfg.from_min:
            raise ValueError("source range is empty (from min == from max)")
        result = cfg.to_min + (x - cfg.from_min) * (cfg.to_max - cfg.to_min) / (cfg.from_max - cfg.from_min)
        if cfg.clamp:
            result = min(max(result, min(cfg.to_min, cfg.to_max)), max(cfg.to_min, cfg.to_max))
        msg["payload"] = _round_half_up(result) if cfg.round else round(result, 6)
        await send(msg)


class Delay(Node):
    """Delays each message, or rate-limits messages to one per interval."""

    type = "delay"
    label = "Delay"
    category = "logic"
    icon = "timer"
    description = "Delays or rate-limits messages."
    inputs = 1
    outputs = 1

    class Config(Node.Config):
        mode: Literal["delay", "rate limit"] = Field(default="delay", title="Mode")
        seconds: float = Field(default=1.0, ge=0, title="Seconds")

    async def on_start(self) -> None:
        self._pending = 0
        self._backlog: deque[Msg] = deque()
        self._pump: asyncio.Task[Any] | None = None

    async def on_message(self, msg: Msg, send: SendFn) -> None:
        if self.config.mode == "delay":
            self._pending += 1
            self._show_pending()
            self.create_task(self._release_later(msg, send))
            return
        self._backlog.append(msg)
        self._show_backlog()
        if self._pump is None or self._pump.done():
            self._pump = self.create_task(self._drain(send))

    async def _release_later(self, msg: Msg, send: SendFn) -> None:
        await asyncio.sleep(self.config.seconds)
        self._pending -= 1
        self._show_pending()
        await send(msg)

    async def _drain(self, send: SendFn) -> None:
        while self._backlog:
            await send(self._backlog.popleft())
            self._show_backlog()
            await asyncio.sleep(self.config.seconds)

    def _show_pending(self) -> None:
        if self._pending:
            self.status("blue", f"delaying {self._pending}")
        else:
            self.clear_status()

    def _show_backlog(self) -> None:
        if self._backlog:
            self.status("blue", f"queued {len(self._backlog)}")
        else:
            self.clear_status()


class Trigger(Node):
    """Sends a message, then optionally a second one after a delay."""

    type = "trigger"
    label = "Trigger"
    category = "logic"
    icon = "hourglass"
    description = "Sends a message, then optionally a second one after a delay."
    inputs = 1
    outputs = 1

    class Config(Node.Config):
        first: str = Field(default="1", title="Send")
        then: str = Field(default="0", title="Then send")
        after: float = Field(default=5.0, ge=0, title="After (s)")

    async def on_start(self) -> None:
        self._timer: asyncio.Task[Any] | None = None

    async def on_message(self, msg: Msg, send: SendFn) -> None:
        if self._timer is None or self._timer.done():
            await send({**msg, "payload": _parse(self.config.first)})
        else:
            # Already triggered: extend the delay instead of resending `first`.
            self._timer.cancel()
        self._timer = self.create_task(self._then(msg, send))
        self.status("blue", "triggered")

    async def _then(self, msg: Msg, send: SendFn) -> None:
        await asyncio.sleep(self.config.after)
        self.clear_status()
        await send({**msg, "payload": _parse(self.config.then)})


class Filter(Node):
    """Passes messages only when their value changed (report by exception)."""

    type = "filter"
    label = "Filter"
    category = "logic"
    icon = "filter"
    description = "Only passes messages whose value changed (report by exception)."
    inputs = 1
    outputs = 1

    class Config(Node.Config):
        mode: Literal["on change", "deadband"] = Field(default="on change", title="Mode")
        band: float = Field(default=0.5, ge=0, title="Deadband")

    async def on_start(self) -> None:
        self._last: dict[str, Any] = {}

    @staticmethod
    def _same(a: Any, b: Any) -> bool:
        # True == 1 in Python, but they are different values for a flow
        return type(a) is type(b) and a == b

    async def on_message(self, msg: Msg, send: SendFn) -> None:
        topic = msg.get("topic", "")
        if self.config.mode == "on change":
            payload = msg.get("payload")
            if topic in self._last and self._same(self._last[topic], payload):
                return
            # keep our own copy: downstream nodes may mutate the payload in place
            self._last[topic] = copy.deepcopy(payload)
        else:
            value = _to_float(msg.get("payload"))
            if value is None:
                self.status("yellow", "not a number")
                return
            self.clear_status()
            if topic in self._last and abs(value - self._last[topic]) < self.config.band:
                return
            self._last[topic] = value
        await send(msg)


NODES = [Switch, Change, Range, Delay, Trigger, Filter]
