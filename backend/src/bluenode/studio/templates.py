"""Starting points offered by "New node" in the Node Studio.

`{type}`, `{label}` and `{cls}` are filled in from the name the user picks.
"""

from __future__ import annotations

TEMPLATES: list[dict[str, str]] = [
    {
        "id": "transform",
        "label": "Transform",
        "description": "Changes each message and passes it on — the most common kind of node.",
        "code": '''\
from bluenode.node import Field, Node


class {cls}(Node):
    """Multiplies the payload by a factor.

    This docstring is the node's help, in Markdown: it is shown in the editor's Help panel.

    ### Inputs
    - `payload` — a number.

    ### Outputs
    - `payload` — the number multiplied by **Factor**.
    - `topic` — set to **Topic** on every message.

    ### Configuration
    - **Factor** — the multiplier (default `2`).
    - **Topic** — the `topic` of every output message (default `result`).

    ### Details
    A payload that is not a number raises an error, which a Catch node can handle.
    """

    type = "{type}"
    label = "{label}"
    category = "function"
    icon = "sparkles"  # any lucide.dev icon name

    # Every field becomes a form field in the editor. Give each one a default.
    class Config(Node.Config):
        factor: float = Field(default=2.0, title="Factor")
        topic: str = Field(default="result", title="Topic", check="slug", hint="Set as msg.topic on every message")

    async def on_message(self, msg, send):
        value = msg.get("payload")
        if not isinstance(value, int | float):
            raise ValueError(f"payload must be a number, got {{value!r}}")
        msg["payload"] = value * self.config.factor
        msg["topic"] = self.config.topic
        await send(msg)
''',
    },
    {
        "id": "router",
        "label": "Router (2 outputs)",
        "description": "Sends each message to one output or the other.",
        "code": '''\
from pydantic import Field

from bluenode.node import Node


class {cls}(Node):
    """Routes messages above a threshold to output 1, the others to output 2.

    ### Inputs
    - `payload` — a number (text such as `"42"` is converted).

    ### Outputs
    1. **Above** — messages whose payload is greater than **Threshold**.
    2. **Below** — all the others.

    ### Configuration
    - **Threshold** — the limit (default `50`).
    """

    type = "{type}"
    label = "{label}"
    category = "logic"
    icon = "git-fork"
    outputs = 2
    output_labels = ["above", "below"]

    class Config(Node.Config):
        threshold: float = Field(default=50, title="Threshold")

    async def on_message(self, msg, send):
        above = float(msg.get("payload", 0)) > self.config.threshold
        await send(msg, 0 if above else 1)
''',
    },
    {
        "id": "source",
        "label": "Source with a timer",
        "description": "Produces messages by itself, every N seconds (no input).",
        "code": '''\
import asyncio
import random

from pydantic import Field

from bluenode.node import Node


class {cls}(Node):
    """Emits a random value every few seconds.

    A source node: it has no input and produces messages by itself while deployed.

    ### Outputs
    - `payload` — a random number between **Min** and **Max**, `topic` = `"random"`.

    ### Configuration
    - **Every (s)** — seconds between two messages.
    - **Min** / **Max** — the range of the values.

    ### Details
    The status under the node shows the last value sent.
    """

    type = "{type}"
    label = "{label}"
    category = "common"
    icon = "dice-5"
    inputs = 0

    class Config(Node.Config):
        every: float = Field(default=5, title="Every (s)", gt=0)
        low: float = Field(default=0, title="Min")
        high: float = Field(default=100, title="Max")

    async def on_start(self):
        # create_task: the loop is cancelled automatically when the node stops
        self.create_task(self.loop())

    async def loop(self):
        while True:
            value = round(random.uniform(self.config.low, self.config.high), 2)
            self.status("green", f"last: {{value}}")
            await self.send(self.new_message(value, topic="random"))
            await asyncio.sleep(self.config.every)
''',
    },
    {
        "id": "service",
        "label": "Call a web service",
        "description": "Calls an HTTP API for each message, with a status while it works.",
        "code": '''\
from typing import Literal

import httpx
from pydantic import Field

from bluenode.node import Node, show_if


class {cls}(Node):
    """Fetches a URL and puts the response in the payload.

    ### Inputs
    - `url` — optional, replaces the configured **URL** for this message.

    ### Outputs
    - `payload` — the JSON response.

    ### Configuration
    - **URL** — the address to call.
    - **Authentication** — `none` or `token`.
    - **Token** — sent as `Authorization: Bearer …` (only shown when Authentication is `token`).

    ### Details
    HTTP errors (4xx/5xx) raise an error that a Catch node can handle.
    """

    type = "{type}"
    label = "{label}"
    category = "network"
    icon = "cloud-download"

    class Config(Node.Config):
        url: str = Field(default="https://httpbin.org/json", title="URL")
        auth: Literal["none", "token"] = Field(default="none", title="Authentication")
        # only shown in the editor when auth == "token"
        token: str = Field(default="", title="Token", json_schema_extra=show_if(auth="token"))

    async def on_start(self):
        headers = {{"Authorization": f"Bearer {{self.config.token}}"}} if self.config.auth == "token" else {{}}
        self.client = httpx.AsyncClient(timeout=10, headers=headers)

    async def on_stop(self):
        await self.client.aclose()

    async def on_message(self, msg, send):
        self.status("blue", "requesting…")
        response = await self.client.get(msg.get("url") or self.config.url)
        response.raise_for_status()
        self.status("green", f"{{response.status_code}}")
        msg["payload"] = response.json()
        await send(msg)
''',
    },
    {
        "id": "blank",
        "label": "Blank",
        "description": "The minimum: a node that passes messages through.",
        "code": '''\
from bluenode.node import Node


class {cls}(Node):
    """Describe what the node does in one sentence.

    The rest of this docstring is the node's help, in Markdown.

    ### Inputs
    - `payload` — what the node expects.

    ### Outputs
    - What the node sends.
    """

    type = "{type}"
    label = "{label}"
    category = "function"

    class Config(Node.Config):
        pass

    async def on_message(self, msg, send):
        await send(msg)
''',
    },
]


def render(template_id: str, name: str) -> str:
    """Fill a template for a node file called `name` (e.g. "my_sensor")."""
    tpl = next((t for t in TEMPLATES if t["id"] == template_id), TEMPLATES[0])
    words = name.split("_")
    return tpl["code"].format(
        type="-".join(words),
        label=" ".join(words).capitalize(),
        cls="".join(w.capitalize() for w in words),
    )
