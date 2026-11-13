"""Dashboard nodes: each one owns a widget on the dashboard.

`self.ui.set(value)` pushes a value to every connected dashboard;
`on_widget(value, send)` receives user interactions.
"""

from __future__ import annotations

import math
from typing import Any, Literal

import jinja2
from pydantic import Field

from ..node import Msg, Node, SendFn
from .common import parse_value


def page_field() -> Any:
    """Dashboard page selector (the editor lists the project's pages)."""
    return Field(default="Home", title="Dashboard page", json_schema_extra={"format": "dashboard-page"})


def _num(value: Any) -> float | None:
    """A finite number (NaN/Infinity are not valid JSON for the dashboard), or None."""
    if isinstance(value, bool):
        return None
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _is_on(value: Any, on_payload: str) -> bool:
    """Interpret a switch value coming from a message or from the widget."""
    if isinstance(value, bool):
        return value
    if isinstance(value, int | float):
        return value != 0
    if isinstance(value, str):
        return value == on_payload or value.strip().lower() in ("true", "1")
    return False


class UiButton(Node):
    """A dashboard button that emits a message when pressed."""

    type = "ui-button"
    label = "Button"
    category = "dashboard"
    icon = "mouse-pointer-click"
    widget = "button"

    class Config(Node.Config):
        group: str = page_field()
        label: str = Field(default="Press me", title="Label")
        payload: str = Field(default="toggle", title="Payload")
        color: str = Field(default="#3b7bff", title="Color", json_schema_extra={"format": "color"})

    async def on_widget(self, value: Any, send: SendFn) -> None:
        await send(self.new_message(parse_value(self.config.payload), self.config.label))


class UiSwitch(Node):
    """An on/off toggle on the dashboard."""

    type = "ui-switch"
    label = "Switch"
    category = "dashboard"
    icon = "toggle-right"
    widget = "switch"

    class Config(Node.Config):
        group: str = page_field()
        label: str = Field(default="Lights", title="Label")
        on: str = Field(default="ON", title="On payload")
        off: str = Field(default="OFF", title="Off payload")

    async def on_start(self) -> None:
        self.ui.set(False)

    async def on_message(self, msg: Msg, send: SendFn) -> None:
        # an incoming message sets the state (and passes through)
        state = _is_on(msg.get("payload"), self.config.on)
        self.ui.set(state)
        await send(msg)

    async def on_widget(self, value: Any, send: SendFn) -> None:
        state = _is_on(value, self.config.on)
        self.ui.set(state)
        payload = self.config.on if state else self.config.off
        await send(self.new_message(parse_value(payload), self.config.label))


class UiSlider(Node):
    """A slider that emits numeric values."""

    type = "ui-slider"
    label = "Slider"
    category = "dashboard"
    icon = "sliders-horizontal"
    widget = "slider"

    class Config(Node.Config):
        group: str = page_field()
        label: str = Field(default="Brightness", title="Label")
        min: float = Field(default=0, title="Min")
        max: float = Field(default=100, title="Max")
        step: float = Field(default=1, title="Step")

    async def on_start(self) -> None:
        self.ui.set(self.config.min)

    async def on_message(self, msg: Msg, send: SendFn) -> None:
        v = _num(msg.get("payload"))
        if v is not None:
            self.ui.set(v)
        await send(msg)

    async def on_widget(self, value: Any, send: SendFn) -> None:
        v = _num(value)
        if v is None:
            return
        self.ui.set(v)
        await send(self.new_message(v, self.config.label))


class UiText(Node):
    """Displays a value as text."""

    type = "ui-text"
    label = "Text"
    category = "dashboard"
    icon = "type"
    outputs = 0
    widget = "text"

    class Config(Node.Config):
        group: str = page_field()
        label: str = Field(default="Status", title="Label")
        format: str = Field(default="{{ payload }}", title="Format")

    async def on_start(self) -> None:
        self._tpl = jinja2.Environment(autoescape=False, undefined=jinja2.ChainableUndefined).from_string(self.config.format)

    async def on_message(self, msg: Msg, send: SendFn) -> None:
        self.ui.set(self._tpl.render(**msg))


class UiGauge(Node):
    """Shows a numeric value on a gauge."""

    type = "ui-gauge"
    label = "Gauge"
    category = "dashboard"
    icon = "gauge"
    outputs = 0
    widget = "gauge"

    class Config(Node.Config):
        group: str = page_field()
        label: str = Field(default="Temperature", title="Label")
        unit: str = Field(default="°C", title="Unit")
        min: float = Field(default=0, title="Min")
        max: float = Field(default=100, title="Max")

    async def on_message(self, msg: Msg, send: SendFn) -> None:
        v = _num(msg.get("payload"))
        if v is None:
            self.status("yellow", "payload is not a number")
            return
        self.clear_status()
        self.ui.set(v)


class UiChart(Node):
    """Plots values over time."""

    type = "ui-chart"
    label = "Chart"
    category = "dashboard"
    icon = "chart-line"
    outputs = 0
    widget = "chart"

    class Config(Node.Config):
        group: str = page_field()
        label: str = Field(default="History", title="Label")
        points: int = Field(default=40, title="Points kept", ge=2, le=1000)
        kind: Literal["line", "area", "bar"] = Field(default="area", title="Type")

    async def on_message(self, msg: Msg, send: SendFn) -> None:
        v = _num(msg.get("payload"))
        if v is None:
            self.status("yellow", "payload is not a number")
            return
        self.clear_status()
        self.ui.append(v, keep=self.config.points)


class UiNotification(Node):
    """Shows a toast on every connected dashboard."""

    type = "ui-notification"
    label = "Notification"
    category = "dashboard"
    icon = "bell"
    outputs = 0
    widget = "notification"

    class Config(Node.Config):
        level: Literal["info", "success", "warning", "error"] = Field(default="info", title="Level")
        duration: float = Field(default=4, title="Duration (s)", gt=0)

    async def on_message(self, msg: Msg, send: SendFn) -> None:
        self.ui.toast(str(msg.get("payload")), self.config.level, self.config.duration)


NODES = [UiButton, UiSwitch, UiSlider, UiText, UiGauge, UiChart, UiNotification]
