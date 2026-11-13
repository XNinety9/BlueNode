"""HTTP in / response / request.

`HTTP in` registers a route in the runtime's HTTP table; the server's
middleware dispatches matching requests to it and waits for an
`HTTP response` node to answer (or times out with 504).
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from typing import Any, Literal

import httpx
from pydantic import Field, field_validator

from ..node import Msg, Node, SendFn

RESPONSE_TIMEOUT = 30.0


@dataclass
class HttpReply:
    status: int = 200
    body: Any = None
    headers: dict[str, str] = field(default_factory=dict)


class HttpTable:
    """Routes registered by HTTP in nodes + requests waiting for a response."""

    def __init__(self) -> None:
        self.routes: dict[tuple[str, str], HttpIn] = {}
        self.pending: dict[str, asyncio.Future[HttpReply]] = {}

    def match(self, method: str, path: str) -> HttpIn | None:
        return self.routes.get((method.upper(), path.rstrip("/") or "/"))


def http_table(node: Node) -> HttpTable:
    rt = node._rt
    table = rt.services.get("http")
    if table is None:
        table = rt.services["http"] = HttpTable()

        # a node failing while handling a request answers it now (500), not after the timeout
        def on_error(src: Node, exc: Exception, msg: Msg | None) -> None:
            fut = table.pending.get((msg or {}).get("_msgid", ""))
            if fut is not None and not fut.done():
                fut.set_result(HttpReply(500, {"error": f"{type(exc).__name__}: {exc}", "node": src.name}))

        rt.error_hooks.append(on_error)
    return table


class HttpIn(Node):
    """Creates an HTTP endpoint."""

    type = "http-in"
    label = "HTTP in"
    category = "network"
    icon = "globe"
    inputs = 0
    outputs = 1

    class Config(Node.Config):
        method: Literal["GET", "POST", "PUT", "DELETE"] = Field(default="GET", title="Method")
        url: str = Field(default="/hook", title="URL", description="/api/… is reserved for BlueNode itself.")

        @field_validator("url")
        @classmethod
        def _not_reserved(cls, v: str) -> str:
            path = "/" + v.strip().strip("/")
            if path == "/api" or path.startswith("/api/"):
                raise ValueError("URLs under /api/ are reserved for BlueNode")
            return v

    def _key(self) -> tuple[str, str]:
        url = "/" + self.config.url.strip("/")
        return (self.config.method, url)

    async def on_start(self) -> None:
        table = http_table(self)
        key = self._key()
        if key in table.routes and table.routes[key] is not self:
            self.status("red", f"{key[0]} {key[1]} already used")
            raise ValueError(f"route {key[0]} {key[1]} already registered")
        table.routes[key] = self
        self.status("green", f"{key[0]} {key[1]}")

    async def on_stop(self) -> None:
        table = http_table(self)
        if table.routes.get(self._key()) is self:
            del table.routes[self._key()]

    async def handle(self, req: dict[str, Any], payload: Any) -> HttpReply:
        """Called by the server middleware."""
        msg = self.new_message(payload, "", req=req)
        fut: asyncio.Future[HttpReply] = asyncio.get_running_loop().create_future()
        table = http_table(self)
        table.pending[msg["_msgid"]] = fut
        try:
            await self.send(msg)
            return await asyncio.wait_for(fut, RESPONSE_TIMEOUT)
        except TimeoutError:
            return HttpReply(504, {"error": "no HTTP response node answered in time"})
        finally:
            table.pending.pop(msg["_msgid"], None)


class HttpResponse(Node):
    """Sends the response to an HTTP in request."""

    type = "http-response"
    label = "HTTP response"
    category = "network"
    icon = "reply"
    inputs = 1
    outputs = 0

    class Config(Node.Config):
        status: int = Field(default=200, title="Status code", ge=100, le=599)

    async def on_message(self, msg: Msg, send: SendFn) -> None:
        fut = http_table(self).pending.get(msg.get("_msgid", ""))
        if fut is None or fut.done():
            raise RuntimeError("no pending HTTP request for this message (was it from an HTTP in node?)")
        status = int(msg.get("statusCode") or self.config.status)
        headers = msg.get("headers") if isinstance(msg.get("headers"), dict) else {}
        fut.set_result(HttpReply(status, msg.get("payload"), headers))


class HttpRequest(Node):
    """Calls an HTTP API."""

    type = "http-request"
    label = "HTTP request"
    category = "network"
    icon = "arrow-down-up"

    class Config(Node.Config):
        method: Literal["GET", "POST", "PUT", "DELETE"] = Field(default="GET", title="Method")
        url: str = Field(default="https://api.open-meteo.com/v1/forecast", title="URL")
        parse: Literal["json", "text", "bytes"] = Field(default="json", title="Return")
        timeout: float = Field(default=10, title="Timeout (s)", gt=0)

    async def on_start(self) -> None:
        self._client = httpx.AsyncClient(timeout=self.config.timeout, follow_redirects=True)

    async def on_stop(self) -> None:
        await self._client.aclose()

    async def on_message(self, msg: Msg, send: SendFn) -> None:
        url = str(msg.get("url") or self.config.url)
        method = str(msg.get("method") or self.config.method).upper()
        kwargs: dict[str, Any] = {}
        if isinstance(msg.get("params"), dict):
            kwargs["params"] = msg["params"]
        if isinstance(msg.get("headers"), dict):
            kwargs["headers"] = msg["headers"]
        if method in ("POST", "PUT"):
            p = msg.get("payload")
            if isinstance(p, dict | list):
                kwargs["json"] = p
            elif isinstance(p, bytes):
                kwargs["content"] = p
            elif p is not None:
                kwargs["content"] = str(p)
        self.status("blue", "requesting…")
        try:
            resp = await self._client.request(method, url, **kwargs)
        except httpx.HTTPError as exc:
            self.status("red", type(exc).__name__)
            raise
        if self.config.parse == "json":
            try:
                body: Any = resp.json()
            except (json.JSONDecodeError, UnicodeDecodeError):
                body = resp.text
        elif self.config.parse == "text":
            body = resp.text
        else:
            body = resp.content
        self.status("green" if resp.is_success else "red", f"{resp.status_code} {resp.reason_phrase}")
        msg["payload"] = body
        msg["statusCode"] = resp.status_code
        msg["responseHeaders"] = dict(resp.headers)
        await send(msg)


NODES = [HttpIn, HttpResponse, HttpRequest]
