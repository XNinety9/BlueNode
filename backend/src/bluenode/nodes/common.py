"""Common nodes: inject, debug, comment, catch, status."""

from __future__ import annotations

import asyncio
import json
import time
from typing import Any, Literal

from pydantic import Field

from ..node import Msg, Node, SendFn, node_list_field, show_if, text_field


def parse_value(raw: str) -> Any:
    """'timestamp' → ms timestamp, valid JSON → parsed value, otherwise the string."""
    if raw == "timestamp":
        return int(time.time() * 1000)
    try:
        return json.loads(raw)
    except (ValueError, TypeError):
        return raw


class Inject(Node):
    """Injects a message manually or on a schedule."""

    type = "inject"
    label = "Inject"
    category = "common"
    icon = "zap"
    inputs = 0
    outputs = 1

    class Config(Node.Config):
        payload: str = Field(default="timestamp", title="Payload")
        topic: str = Field(default="", title="Topic")
        repeat: Literal["none", "interval", "cron"] = Field(default="none", title="Repeat")
        interval: float = Field(default=60, title="Interval (s)", ge=0.1, json_schema_extra=show_if(repeat="interval"))
        once: bool = Field(default=False, title="Inject once at start")

    async def on_start(self) -> None:
        cfg = self.config
        if cfg.once:
            self.create_task(self._later(0.1))
        if cfg.repeat == "interval":
            self.create_task(self._every(cfg.interval))
            self.status("grey", f"every {cfg.interval:g}s")
        elif cfg.repeat == "cron":
            self.status("yellow", "cron not supported yet")

    async def _later(self, delay: float) -> None:
        await asyncio.sleep(delay)
        await self.trigger()

    async def _every(self, seconds: float) -> None:
        while True:
            await asyncio.sleep(seconds)
            await self.trigger()

    async def trigger(self) -> None:
        await self.send(self.new_message(parse_value(self.config.payload), self.config.topic))


class Debug(Node):
    """Displays messages in the debug console."""

    type = "debug"
    label = "Debug"
    category = "common"
    icon = "bug"
    inputs = 1
    outputs = 0

    class Config(Node.Config):
        output: str = Field(default="msg.payload", title="Output")
        active: bool = Field(default=True, title="Active")
        console: bool = Field(default=False, title="Also log to server console")

    async def on_message(self, msg: Msg, send: SendFn) -> None:
        if not self.config.active:
            return
        self._rt.debug(self, msg)
        if self.config.console:
            self.log.info("%s", msg.get("payload") if self.config.output == "msg.payload" else msg)


class Comment(Node):
    """A note on the canvas. Does nothing."""

    type = "comment"
    label = "Comment"
    category = "common"
    icon = "message-square-text"
    inputs = 0
    outputs = 0

    class Config(Node.Config):
        text: str = text_field(title="Text")

    async def on_message(self, msg: Msg, send: SendFn) -> None:
        """A comment never forwards anything."""


class Catch(Node):
    """Catches errors thrown by nodes in the same flow."""

    type = "catch"
    label = "Catch"
    category = "common"
    icon = "shield-alert"
    inputs = 1  # fed by the runtime, not by wires
    outputs = 1

    class Config(Node.Config):
        scope: Literal["all nodes", "selected nodes"] = Field(default="all nodes", title="Scope")
        nodes: list[str] = node_list_field("Catch errors from", scope="selected nodes")

    def watches(self, node_id: str) -> bool:
        return self.config.scope == "all nodes" or node_id in self.config.nodes

    @classmethod
    def describe(cls) -> dict[str, Any]:
        return {**super().describe(), "inputs": 0}


class Status(Node):
    """Reports status changes of the other nodes of the flow."""

    type = "status"
    label = "Status"
    category = "common"
    icon = "activity"
    inputs = 1  # fed by the runtime, not by wires
    outputs = 1

    class Config(Node.Config):
        scope: Literal["all nodes", "selected nodes"] = Field(default="all nodes", title="Scope")
        nodes: list[str] = node_list_field("Report status of", scope="selected nodes")

    def watches(self, node_id: str) -> bool:
        return self.config.scope == "all nodes" or node_id in self.config.nodes

    @classmethod
    def describe(cls) -> dict[str, Any]:
        return {**super().describe(), "inputs": 0}


NODES = [Inject, Debug, Comment, Catch, Status]
