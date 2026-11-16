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
        v = value.strip().lower()
        return v == on_payload.strip().lower() or v in ("true", "1")
    return False


class UiButton(Node):
    """A dashboard button that emits a message when pressed.

    Shows a button on a dashboard page. Each press sends one message into the flow. Messages received
    on its input are passed on unchanged.

    ### Inputs
    - Any message. It is passed on unchanged; the button does not display it.

    ### Outputs
    - **Output** — one message per press: `payload` is the **Payload** setting, `topic` is the **Label**.

    ### Configuration
    - **Dashboard page** — the dashboard page where the button appears. Default `Home`.
    - **Label** — text shown on the button, also used as the `topic` of its messages. Default `Press me`.
    - **Payload** — the value sent on each press. Valid JSON is parsed (`1`, `true`, `{"cmd": "on"}`), other
      text is sent as text, and `timestamp` sends the current time in milliseconds. Default `toggle`.
    - **Color** — color of the button. Default `#3b7bff`.

    ### Details
    - A press sends the message at once; no status is shown.
    - Example: **Label** `Lights` and **Payload** `{"on": true}` send `payload` `{"on": true}` and `topic` `Lights` on each press.
    """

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
    """An on/off toggle on the dashboard.

    Shows a switch on a dashboard page. Flipping it sends the **On payload** or **Off payload**. An incoming
    message sets the switch to its state.

    ### Inputs
    - `payload` — sets the switch. It is on when the payload is exactly **On payload**, `true`, `1`, or a
      non-zero number; anything else turns it off. The message is passed on unchanged.

    ### Outputs
    - **Output** — one message each time the user flips the switch: `payload` is **On payload** or
      **Off payload**, `topic` is the **Label**. Incoming messages are also passed on here, unchanged.

    ### Configuration
    - **Dashboard page** — the dashboard page where the switch appears. Default `Home`.
    - **Label** — text shown next to the switch, also used as the `topic` of its messages. Default `Lights`.
    - **On payload** — payload sent when the switch is turned on, and the text that means "on" in incoming
      messages. Default `ON`.
    - **Off payload** — payload sent when the switch is turned off. Default `OFF`.

    ### Details
    - The switch starts off when the flow is deployed.
    - Incoming text is "on" when it equals **On payload** or is `true` / `1` — in any case, so `on`, `On`
      and `ON` all turn the switch on with the default **On payload** `ON`.
    - Example: **On payload** `ON` and **Off payload** `OFF`: each flip sends `payload` `"ON"` or `"OFF"`.
    """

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
    """A slider that emits numeric values.

    Shows a slider on a dashboard page. Moving it sends its value, and an incoming number moves it.

    ### Inputs
    - `payload` — a number, or numeric text: moves the slider to that value. Other values do not move the
      slider. The message is passed on unchanged.

    ### Outputs
    - **Output** — one message each time the slider is moved: `payload` is the number (a float, e.g. `42.0`),
      `topic` is the **Label**. Incoming messages are also passed on here, unchanged.

    ### Configuration
    - **Dashboard page** — the dashboard page where the slider appears. Default `Home`.
    - **Label** — text shown on the slider, also used as the `topic` of its messages. Default `Brightness`.
    - **Min** — lowest value of the slider. Default 0.
    - **Max** — highest value of the slider. Default 100.
    - **Step** — increment of the slider. Default 1.

    ### Details
    - The slider starts at **Min** when the flow is deployed.
    - The node does not limit incoming values to **Min** – **Max**.
    """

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
    """Displays a value as text.

    Shows the message as text on a dashboard page, formatted with a template. The text is refreshed
    each time a message arrives.

    ### Inputs
    - Any message. The **Format** template is rendered with the message properties, such as `{{ payload }}`
      or `{{ topic }}`.

    ### Configuration
    - **Dashboard page** — the dashboard page where the text appears. Default `Home`.
    - **Label** — caption shown above the text. Default `Status`.
    - **Format** — the Jinja2 template of the displayed text. Default `{{ payload }}`, e.g. `Temp: {{ payload }} °C`.

    ### Details
    - This node has no output.
    - A property that does not exist shows as empty text.
    - Round a number with `{{ payload | round(1) }}`; show an object as JSON with `{{ payload | tojson }}`.
    - A syntax error in **Format** stops the node at deploy time (red status).
    """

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
        self.ui.set(self._tpl.render(msg))  # a mapping: any key is fine, even `self`


class UiGauge(Node):
    """Shows a numeric value on a gauge.

    Shows the number in `payload` on a dial that goes from **Min** to **Max**.

    ### Inputs
    - `payload` — a number, or numeric text. Anything else is not shown, and the node shows a yellow status.

    ### Configuration
    - **Dashboard page** — the dashboard page where the gauge appears. Default `Home`.
    - **Label** — caption of the gauge. Default `Temperature`.
    - **Unit** — unit shown next to the value. Default `°C`.
    - **Min** — value at the start of the dial. Default 0.
    - **Max** — value at the end of the dial. Default 100.

    ### Details
    - This node has no output.
    - The status is yellow `payload is not a number` after a non-numeric message, and is cleared when a number arrives.
    - The node does not limit the value to **Min** – **Max**.
    """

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
    """Plots values over time.

    Draws a chart of the numbers that arrive: each message adds a point, and the oldest points are dropped.

    ### Inputs
    - `payload` — a number, or numeric text. Anything else is ignored, and the node shows a yellow status.

    ### Configuration
    - **Dashboard page** — the dashboard page where the chart appears. Default `Home`.
    - **Label** — title of the chart. Default `History`.
    - **Points kept** — how many points are shown, from 2 to 1000. Default 40.
    - **Type** — drawing style: `line`, `area` (default) or `bar`.

    ### Details
    - This node has no output.
    - Each point is timestamped with the time it arrived.
    - Points are kept in memory and are lost when the runtime restarts.
    """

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
    """Shows a toast on every connected dashboard.

    Pops up a short notification on the dashboards, for example to report an event or an alert.

    ### Inputs
    - `payload` — the text of the notification. Any value is converted to text, so `None` shows as `None`.

    ### Configuration
    - **Level** — kind of notification: `info` (default), `success`, `warning` or `error`.
    - **Duration (s)** — how long the notification stays on screen, in seconds. Greater than 0. Default 4.

    ### Details
    - This node has no output: the message ends here.
    - Notifications are not stored: a dashboard opened later does not show past notifications.
    - Example: a message with `payload` `Door opened` and **Level** `warning` shows a warning toast for 4 seconds.
    """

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


class UiFlow(Node):
    """Shows a flow, live, in a dashboard cell, and lets you use it.

    The cell draws the nodes and wires of a flow tab as in the editor: their status under each node,
    each message as a pulse on its wire. It cannot be edited there.

    ### Configuration
    - **Dashboard page** — the dashboard page where the flow appears. Default `Home`.
    - **Title** — shown at the top of the cell. Empty (default): the name of the flow tab.
    - **Flow** — the flow tab to show. Empty (default): the tab this node is in.
    - **Interactive** — tapping an Inject node injects, a Button node presses it, a Switch node
      toggles it. On by default. Off: the flow is only shown.

    ### Details
    - Tapping any other node shows its status and the last message it sent.
    - The drawing is zoomed to fit the cell, whatever its size: a wide, low cell suits a flow laid
      out from left to right.
    - The cell shows the flows as edited in the editor, deployed or not.
    """

    type = "ui-flow"
    label = "Flow view"
    category = "dashboard"
    icon = "workflow"
    widget = "flow"
    inputs = 0
    outputs = 0

    class Config(Node.Config):
        group: str = page_field()
        label: str = Field(default="", title="Title", max_length=200)
        flow: str = Field(default="", title="Flow", max_length=200, json_schema_extra={"format": "flow-tab"})
        interactive: bool = Field(default=True, title="Interactive")

    async def on_message(self, msg: Msg, send: SendFn) -> None:
        """No input: nothing to pass on (and no output to pass it on)."""


NODES = [UiButton, UiSwitch, UiSlider, UiText, UiGauge, UiChart, UiNotification, UiFlow]
