"""The palette's HTTP routes: the only place they are declared (server.py calls `register`)."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from ..registry import Registry
from ..studio.service import Studio
from .files import install_file, preview_file
from .tokens import PreviewStore


class FilePreviewIn(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    code: str


class TokenIn(BaseModel):
    token: str = Field(min_length=1, max_length=200)


def register(app: FastAPI, studio: Studio, registry: Registry) -> None:
    previews = PreviewStore()

    def take(token: str, kind: str) -> dict[str, Any]:
        try:
            return previews.take(token, kind)
        except KeyError as exc:
            raise HTTPException(409, "this preview expired or was already installed: preview it again") from exc

    @app.post("/api/palette/install/file/preview")
    async def install_file_preview(body: FilePreviewIn) -> dict[str, Any]:
        try:
            preview = await preview_file(studio, body.filename, body.code)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        return {**preview, "token": previews.put("file", preview)}

    @app.post("/api/palette/install/file")
    async def install_file_route(body: TokenIn) -> dict[str, Any]:
        return await install_file(studio, take(body.token, "file"))
