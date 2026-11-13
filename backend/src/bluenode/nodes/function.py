"""The Function node: user Python code run on every message."""

from __future__ import annotations

import asyncio
import inspect
from typing import Any

from pydantic import Field

from ..node import Msg, Node, SendFn, code_field

DEFAULT_CODE = """\
async def on_message(msg, send):
    # msg is a dict: msg["payload"], msg["topic"], …
    # use context / flow / global_ to keep state, node.status(...) to show a status
    await send(msg)
"""


class Function(Node):
    """Runs Python code on each message.

    The code defines `on_message(msg, send)` (sync or async). It may also define
    `on_start()` and `on_stop()`. Available names: `context`, `flow`, `global_`
    (key/value stores), `node` (status(), log, ui), `send`.
    Returning a message from on_message sends it, like Node-RED.
    """

    type = "function"
    label = "Function"
    category = "function"
    icon = "code"

    class Config(Node.Config):
        code: str = code_field(DEFAULT_CODE)
        outputs: int = Field(default=1, title="Outputs", ge=1, le=10)

    async def on_start(self) -> None:
        ns: dict[str, Any] = {
            "__name__": f"bluenode_function_{self.id}",
            "context": self.context,
            "flow": self.flow,
            "global_": self.global_,
            "node": self,
            "send": self._user_send,
        }
        try:
            code = compile(self.config.code, f"<function {self.name}>", "exec")
        except SyntaxError as exc:
            self.status("red", f"syntax error line {exc.lineno}: {exc.msg}")
            raise
        exec(code, ns)  # noqa: S102 - running user code is the point of this node
        self._handler = ns.get("on_message")
        if not callable(self._handler):
            self.status("red", "on_message(msg, send) is not defined")
            raise RuntimeError("the code must define on_message(msg, send)")
        self._on_stop = ns.get("on_stop")
        on_start = ns.get("on_start")
        if callable(on_start):
            res = on_start()
            if inspect.isawaitable(res):
                await res

    def _user_send(self, msg: Any, output: int = 0) -> asyncio.Task[None]:
        """`send` given to user code: works with or without `await`, even from a sync function."""
        return self.create_task(self.send(msg, output))

    async def on_message(self, msg: Msg, send: SendFn) -> None:
        res = self._handler(msg, self._user_send)
        if inspect.isawaitable(res):
            res = await res
        if res is None:
            return
        if not isinstance(res, dict | list):
            raise TypeError(
                f"on_message must return a message (dict), a list of messages or None — got {type(res).__name__}"
            )
        await send(res)

    async def on_stop(self) -> None:
        if callable(getattr(self, "_on_stop", None)):
            res = self._on_stop()
            if inspect.isawaitable(res):
                await res


NODES = [Function]
