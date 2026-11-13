"""Storage nodes: read and write files."""

import asyncio
import json
from pathlib import Path
from typing import Any, Literal

from pydantic import Field

from bluenode.node import Msg, Node, SendFn


def _encode(payload: Any, newline: bool) -> bytes:
    if isinstance(payload, bytes):
        return payload
    # JSON for structures and JSON literals (None → null, True → true); plain text otherwise
    text = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False, default=str)
    return (text + "\n" if newline else text).encode("utf-8")


def _write(path: Path, data: bytes, append: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("ab" if append else "wb") as f:
        f.write(data)


class FileIn(Node):
    """Reads a file."""

    type = "file-in"
    label = "File in"
    category = "storage"
    icon = "file-input"
    description = "Reads a file."
    inputs = 1
    outputs = 1

    class Config(Node.Config):
        path: str = Field(default="/data/input.txt", title="Path")
        mode: Literal["text", "lines", "bytes"] = Field(default="text", title="Output")

    async def on_message(self, msg: Msg, send: SendFn) -> None:
        name = msg.get("filename")
        path = Path(name) if isinstance(name, str) and name else Path(self.config.path)
        if self.config.mode == "bytes":
            msg["payload"] = await asyncio.to_thread(path.read_bytes)
            await send(msg)
        elif self.config.mode == "text":
            msg["payload"] = await asyncio.to_thread(path.read_text, encoding="utf-8")
            await send(msg)
        else:
            text = await asyncio.to_thread(path.read_text, encoding="utf-8")
            # only real line breaks (\n, \r\n) — not the exotic separators splitlines() knows
            lines = text.split("\n")
            if lines and lines[-1] == "":
                lines.pop()
            lines = [line.removesuffix("\r") for line in lines]
            for i, line in enumerate(lines):
                await send({**msg, "payload": line, "parts": {"index": i, "count": len(lines)}})


class FileOut(Node):
    """Writes, appends to or deletes a file."""

    type = "file-out"
    label = "File out"
    category = "storage"
    icon = "file-output"
    description = "Writes or appends to a file."
    inputs = 1
    outputs = 1

    class Config(Node.Config):
        path: str = Field(default="/data/log.csv", title="Path")
        mode: Literal["append", "overwrite", "delete"] = Field(default="append", title="Action")
        newline: bool = Field(default=True, title="Add newline")

    async def on_message(self, msg: Msg, send: SendFn) -> None:
        path = Path(self.config.path)
        if self.config.mode == "delete":
            await asyncio.to_thread(path.unlink, missing_ok=True)
        else:
            data = _encode(msg.get("payload"), self.config.newline)
            await asyncio.to_thread(_write, path, data, self.config.mode == "append")
        await send(msg)


NODES = [FileIn, FileOut]
