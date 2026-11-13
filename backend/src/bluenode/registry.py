"""Node type registry: built-in nodes + plugins discovered via entry points.

A plugin is a pip package declaring, in its pyproject.toml:

    [project.entry-points."bluenode.nodes"]
    my_plugin = "my_plugin"          # a module exposing NODES = [MyNode, ...]
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from importlib import metadata
from types import ModuleType
from typing import Any

from .node import Node

log = logging.getLogger("bluenode.registry")
ENTRY_POINT_GROUP = "bluenode.nodes"


class Registry:
    def __init__(self) -> None:
        self._types: dict[str, type[Node]] = {}

    def register(self, cls: type[Node]) -> None:
        if not cls.type:
            raise ValueError(f"{cls.__name__} has no `type`")
        if cls.type in self._types and self._types[cls.type] is not cls:
            log.warning("node type %r redefined by %s", cls.type, cls.__module__)
        self._types[cls.type] = cls

    def register_all(self, classes: Iterable[type[Node]]) -> None:
        for cls in classes:
            self.register(cls)

    def get(self, type_: str) -> type[Node] | None:
        return self._types.get(type_)

    def describe(self) -> list[dict[str, Any]]:
        return [cls.describe() for cls in self._types.values()]

    def __contains__(self, type_: str) -> bool:
        return type_ in self._types

    def load_entry_points(self) -> None:
        for ep in metadata.entry_points(group=ENTRY_POINT_GROUP):
            try:
                self.register_all(_classes_from(ep.load()))
                log.info("loaded nodes from %s", ep.value)
            except Exception:  # noqa: BLE001 - a broken plugin must not kill the runtime
                log.exception("failed to load node plugin %s", ep.value)


def _classes_from(obj: Any) -> list[type[Node]]:
    if isinstance(obj, ModuleType):
        if hasattr(obj, "load"):
            return list(obj.load())
        return list(getattr(obj, "NODES", []))
    if callable(obj) and not isinstance(obj, type):
        return list(obj())
    return list(obj)


def default_registry() -> Registry:
    from . import nodes

    reg = Registry()
    reg.register_all(nodes.load())
    reg.load_entry_points()  # third-party plugins (and core again, harmlessly)
    return reg
