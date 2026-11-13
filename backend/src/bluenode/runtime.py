"""The flow runtime: instantiates nodes, routes messages, deploys changes."""

from __future__ import annotations

import asyncio
import copy
import logging
import os
import re
import time
import traceback
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from pydantic import ValidationError

from .events import EventBus, sanitize
from .node import Context, Msg, Node, new_msgid
from .registry import Registry

log = logging.getLogger("bluenode.runtime")

DEBUG_BUFFER = 500

_ENV_REF = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-([^}]*))?\}")


def expand_env(value: Any) -> Any:
    """Replace ${VAR} / ${VAR:-default} in config strings with environment variables.

    Applied when a node starts, never to what is saved: the project keeps the placeholder.
    A value that is exactly one reference to a number stays a string — Pydantic coerces it.
    """
    if isinstance(value, str):
        return _ENV_REF.sub(lambda m: os.environ.get(m.group(1), m.group(2) or ""), value)
    if isinstance(value, dict):
        return {k: expand_env(v) for k, v in value.items()}
    if isinstance(value, list):
        return [expand_env(v) for v in value]
    return value


@dataclass
class NodeDef:
    id: str
    type: str
    flow_id: str
    config: dict[str, Any] = field(default_factory=dict)
    position: tuple[float, float] = (0.0, 0.0)
    wires: list[list[str]] = field(default_factory=list)

    def same_instance(self, other: NodeDef, registry: Registry) -> bool:
        """True if `other` can keep the running instance (only position/wires changed).

        Configs are compared after validation, so `{}` and `{"x": <default>}` are equal.
        """
        if self.type != other.type or self.flow_id != other.flow_id:
            return False
        return _effective(self, registry) == _effective(other, registry)


def _effective(d: NodeDef, registry: Registry) -> Any:
    cls = registry.get(d.type)
    if cls is None:
        return d.config
    try:
        return cls.Config.model_validate(d.config).model_dump(mode="json")
    except ValidationError:
        return d.config


@dataclass
class FlowDef:
    id: str
    label: str
    nodes: list[NodeDef] = field(default_factory=list)


@dataclass
class DeployResult:
    started: int = 0
    stopped: int = 0
    rewired: int = 0
    errors: dict[str, str] = field(default_factory=dict)


class Runtime:
    def __init__(self, registry: Registry, bus: EventBus | None = None) -> None:
        self.registry = registry
        self.bus = bus or EventBus()
        self.flows: list[FlowDef] = []
        self.defs: dict[str, NodeDef] = {}
        self.nodes: dict[str, Node] = {}
        self.statuses: dict[str, dict[str, str]] = {}
        self.widget_values: dict[str, Any] = {}
        self.widget_series: dict[str, list[dict[str, float]]] = {}
        self.debug_log: deque[dict[str, Any]] = deque(maxlen=DEBUG_BUFFER)
        self.global_context = Context()
        self._flow_ctx: dict[str, Context] = {}
        self._seq = 0
        self._lock = asyncio.Lock()
        self.rev = 0
        self._held_status_nodes: set[str] = set()
        # shared services that nodes may register into (HTTP routes, brokers…)
        self.services: dict[str, Any] = {}
        # called on every node error (e.g. the HTTP table answers pending requests with a 500)
        self.error_hooks: list[Callable[[Node, Exception, Msg | None], None]] = []

    # ------------------------------------------------------------------ deploy

    async def deploy(self, flows: list[FlowDef]) -> DeployResult:
        """Apply a new set of flows, restarting only the nodes that changed."""
        async with self._lock:
            res = DeployResult()
            new_defs = {n.id: n for f in flows for n in f.nodes}

            # 1. stop removed or modified nodes
            to_stop = [
                nid
                for nid, old in self.defs.items()
                if nid not in new_defs
                or not old.same_instance(new_defs[nid], self.registry)
                # the node's class was reloaded (Node Studio) → restart with the new code
                or (nid in self.nodes and type(self.nodes[nid]) is not self.registry.get(old.type))
            ]
            await asyncio.gather(*(self._stop_node(nid) for nid in to_stop))
            res.stopped = len(to_stop)

            # 2. swap definitions (wires take effect immediately for kept nodes)
            for nid, d in new_defs.items():
                old = self.defs.get(nid)
                if old and nid in self.nodes and old.wires != d.wires:
                    res.rewired += 1
            self.flows = flows
            self.defs = new_defs
            for gone in set(self._flow_ctx) - {f.id for f in flows}:
                del self._flow_ctx[gone]

            # 3. start new / modified nodes
            to_start = [d for nid, d in new_defs.items() if nid not in self.nodes]
            # Status nodes started now get every status once, by replay after all nodes started,
            # whatever the start order — so live delivery to them is held back meanwhile
            self._held_status_nodes = {d.id for d in to_start if d.type == "status"}
            for d in to_start:
                err = await self._start_node(d)
                if err:
                    res.errors[d.id] = err
                else:
                    res.started += 1

            # new Status nodes learn the statuses set before they existed (start order is arbitrary)
            for d in to_start:
                status_node = self.nodes.get(d.id)
                if status_node is None or status_node.type != "status":
                    continue
                for nid, st in self.statuses.items():
                    src = self.nodes.get(nid)
                    if (
                        src is not None
                        and src.flow_id == status_node.flow_id
                        and src is not status_node
                        and self._watches(status_node, nid)
                    ):
                        status_node._deliver(self._status_msg(src, st))
            self._held_status_nodes = set()

            self.rev += 1
            self.bus.emit({"t": "deployed", "rev": self.rev})
            log.info("deployed rev %s: %s", self.rev, res)
            return res

    async def _start_node(self, d: NodeDef) -> str | None:
        cls = self.registry.get(d.type)
        if cls is None:
            self.set_status(d.id, {"color": "red", "text": f"unknown type {d.type}"})
            return f"unknown node type {d.type!r}"
        try:
            cfg = cls.Config.model_validate(expand_env(d.config))
        except ValidationError as exc:
            first = exc.errors()[0]
            text = f"{'.'.join(map(str, first['loc']))}: {first['msg']}"
            self.set_status(d.id, {"color": "red", "text": f"invalid config — {text}"})
            return text
        node = cls(d.id, cfg, self, d.flow_id)
        self.nodes[d.id] = node
        try:
            await node._start()
        except Exception as exc:  # noqa: BLE001
            # a node that failed to start is not running: wires skip it instead of
            # queueing messages nobody will ever process
            self.nodes.pop(d.id, None)
            self.report_error(node, exc, None)
            if d.id not in self.statuses:
                self.set_status(d.id, {"color": "red", "text": f"failed to start — {type(exc).__name__}: {exc}"})
            try:
                await node._stop()
            except Exception:  # noqa: BLE001
                log.exception("cleanup after failed start of %s", d.id)
            return f"{type(exc).__name__}: {exc}"
        return None

    async def _stop_node(self, node_id: str) -> None:
        node = self.nodes.pop(node_id, None)
        self.set_status(node_id, None)
        self.widget_values.pop(node_id, None)
        self.widget_series.pop(node_id, None)
        if node is None:
            return
        try:
            await asyncio.wait_for(node._stop(), timeout=5)
        except Exception:  # noqa: BLE001
            log.exception("error while stopping %s", node_id)

    async def stop(self) -> None:
        async with self._lock:
            await asyncio.gather(*(self._stop_node(nid) for nid in list(self.nodes)))

    # ----------------------------------------------------------------- routing

    async def route(self, node: Node, msg: Msg, output: int) -> None:
        """Called by Node.send(): deliver `msg` to everything wired to `output`."""
        msg.setdefault("_msgid", new_msgid())
        self._log(node, msg, "output", output)
        d = self.defs.get(node.id)
        if d is None or output >= len(d.wires):
            return
        targets = [self.nodes[t] for t in d.wires[output] if t in self.nodes]
        if not targets:
            return
        clean = sanitize(msg)
        for i, target in enumerate(targets):
            # the first receiver gets the original, others a copy (bytes are shared: immutable)
            target._deliver(msg if i == 0 else copy.deepcopy(msg))
            self.bus.emit({"t": "wire", "edge": f"{node.id}:{output}->{target.id}", "msg": clean})

    def inject(self, node_id: str, msg: Msg | None = None) -> bool:
        """Trigger a node from outside (inject button)."""
        node = self.nodes.get(node_id)
        if node is None:
            return False
        trigger = getattr(node, "trigger", None)
        if callable(trigger):
            node.create_task(trigger())
        elif msg is not None:
            node._deliver(msg)
        return True

    async def widget_input(self, node_id: str, value: Any) -> bool:
        node = self.nodes.get(node_id)
        if node is None:
            return False
        try:
            await node.on_widget(value, node.send)
        except Exception as exc:  # noqa: BLE001
            self.report_error(node, exc, None)
        return True

    # -------------------------------------------------------- node → runtime API

    def set_status(self, node_id: str, status: dict[str, str] | None) -> None:
        if status is None:
            if self.statuses.pop(node_id, None) is None:
                return
        else:
            if self.statuses.get(node_id) == status:
                return
            self.statuses[node_id] = status
        self.bus.emit({"t": "status", "node": node_id, "status": status})
        # feed "status" nodes of the same flow
        src = self.nodes.get(node_id)
        if status is not None and src is not None:
            for n in self._nodes_of_type("status", src.flow_id):
                if n is not src and n.id not in self._held_status_nodes and self._watches(n, src.id):
                    n._deliver(self._status_msg(src, status))

    @staticmethod
    def _watches(observer: Node, node_id: str) -> bool:
        """Catch/Status nodes may be restricted to some nodes (scope = selected nodes)."""
        watches = getattr(observer, "watches", None)
        return watches(node_id) if callable(watches) else True

    @staticmethod
    def _status_msg(src: Node, status: dict[str, str]) -> Msg:
        return {
            "_msgid": new_msgid(),
            "payload": status.get("text"),
            "status": {**status, "source": {"id": src.id, "type": src.type, "name": src.name}},
        }

    def report_error(self, node: Node, exc: Exception, msg: Msg | None) -> None:
        text = f"{type(exc).__name__}: {exc}"
        log.warning("node %s (%s) error: %s", node.id, node.type, text)
        log.debug("".join(traceback.format_exception(exc)))
        err_msg: Msg = dict(msg) if msg else {"_msgid": new_msgid()}
        err_msg["error"] = {"message": text, "source": {"id": node.id, "type": node.type, "name": node.name}}
        self._log(node, err_msg, "error", 0, level="error")
        for hook in list(self.error_hooks):
            try:
                hook(node, exc, msg)
            except Exception:  # noqa: BLE001
                log.exception("error hook failed")
        for c in self._nodes_of_type("catch", node.flow_id):
            if c is not node and self._watches(c, node.id):
                c._deliver(copy.deepcopy(err_msg))

    def debug(self, node: Node, value: Any) -> None:
        """Used by Debug nodes."""
        self._log(node, value if isinstance(value, dict) else {"payload": value}, "debug", 0)

    def flow_context(self, flow_id: str) -> Context:
        return self._flow_ctx.setdefault(flow_id, Context())

    def set_widget_value(self, node_id: str, value: Any) -> None:
        self.widget_values[node_id] = value
        self.bus.emit({"t": "value", "node": node_id, "value": sanitize(value)})

    def append_widget_point(self, node_id: str, value: float, keep: int = 50) -> None:
        point = {"t": time.time() * 1000, "v": float(value)}
        series = self.widget_series.setdefault(node_id, [])
        series.append(point)
        del series[:-keep]
        self.bus.emit({"t": "point", "node": node_id, "point": point, "keep": keep})

    def toast(self, text: str, level: str = "info", duration: float | None = None) -> None:
        event: dict[str, Any] = {"t": "toast", "text": text, "level": level}
        if duration is not None:
            event["duration"] = duration
        self.bus.emit(event)

    # ----------------------------------------------------------------- helpers

    def _nodes_of_type(self, type_: str, flow_id: str) -> list[Node]:
        return [n for n in self.nodes.values() if n.type == type_ and n.flow_id == flow_id]

    def _log(self, node: Node, msg: Msg, kind: str, output: int, level: str = "info") -> None:
        self._seq += 1
        entry = {
            "id": self._seq,
            "time": time.time() * 1000,
            "nodeId": node.id,
            "nodeName": node.name,
            "nodeType": node.type,
            "tabId": node.flow_id,
            "kind": kind,
            "output": output,
            "topic": msg.get("topic") if isinstance(msg.get("topic"), str) else None,
            "value": sanitize(msg),
            "level": level,
        }
        self.debug_log.append(entry)
        self.bus.emit({"t": "log", "entry": entry})

    def snapshot(self) -> dict[str, Any]:
        """Full state sent to a client when it connects."""
        return {
            "t": "snapshot",
            "rev": self.rev,
            "statuses": self.statuses,
            "values": {k: sanitize(v) for k, v in self.widget_values.items()},
            "series": self.widget_series,
            "log": list(self.debug_log)[-200:],
        }
