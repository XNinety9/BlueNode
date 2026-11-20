"""Preview tokens: what the user was shown is kept in memory until it is installed, or for 10 minutes.

A token is single use: `take` removes it, so an install cannot be replayed. A token taken with another
kind (a file preview taken as a git one) is refused, and removed too.
"""

from __future__ import annotations

import secrets
import time
from typing import Any

TTL = 600.0  # seconds


class PreviewStore:
    def __init__(self) -> None:
        self._items: dict[str, tuple[float, str, Any]] = {}  # token -> (issued at, kind, data)

    def put(self, kind: str, data: Any) -> str:
        self._purge()
        token = secrets.token_urlsafe(16)
        self._items[token] = (time.monotonic(), kind, data)
        return token

    def take(self, token: str, kind: str) -> Any:
        """The data of the token. KeyError when unknown, expired, of another kind, or already taken."""
        self._purge()
        item = self._items.pop(token, None)
        if item is None or item[1] != kind:
            raise KeyError(token)
        return item[2]

    def _purge(self) -> None:
        now = time.monotonic()
        for token in [t for t, (issued, _, _) in self._items.items() if now - issued > TTL]:
            del self._items[token]
