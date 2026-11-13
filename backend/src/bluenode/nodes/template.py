"""Template node: renders a Jinja2 template with the message as context."""

import json
from typing import Literal

import jinja2
import yaml
from pydantic import Field

from bluenode.node import Msg, Node, SendFn, text_field


class Template(Node):
    """Renders a Jinja2 template into msg.payload."""

    type = "template"
    label = "Template"
    category = "function"
    icon = "file-text"
    description = "Renders a Jinja2 template into msg.payload."
    inputs = 1
    outputs = 1

    class Config(Node.Config):
        template: str = text_field(default="Temperature is {{ payload }}°C", title="Template")
        format: Literal["text", "json", "yaml"] = Field(default="text", title="Output as")

    async def on_start(self) -> None:
        self._template = jinja2.Environment(autoescape=False, undefined=jinja2.ChainableUndefined).from_string(self.config.template)

    async def on_message(self, msg: Msg, send: SendFn) -> None:
        rendered = self._template.render(msg)
        if self.config.format == "json":
            msg["payload"] = json.loads(rendered)
        elif self.config.format == "yaml":
            msg["payload"] = yaml.safe_load(rendered)
        else:
            msg["payload"] = rendered
        await send(msg)


NODES = [Template]
