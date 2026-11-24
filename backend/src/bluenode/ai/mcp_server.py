"""The MCP server: the tools an AI client uses to build, run and read flows in its own tabs.

Mounted by the app at `/mcp` (streamable HTTP). The AI reads every tab, but changes, deletes and triggers
only the tabs it made (owner "ai"); the rules live in `AiWorkspace`.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from ..fields import validate_config
from .workspace import AiError, AiWorkspace, ChangeResult, from_api_tab, mask_secrets

if TYPE_CHECKING:
    from ..registry import Registry
    from ..runtime import Runtime
    from ..server import ApiFlows

INSTRUCTIONS = """\
BlueNode is a flow-based automation tool, like Node-RED: nodes pass messages along wires. A message is a
JSON object; most nodes read and write `msg.payload`.

You build flows in your own tabs (AI tabs). You can read every tab, but you can only change, delete and
trigger nodes of the tabs you made. The user sees each of your changes in the editor and can undo it.

A flow is a list of nodes:
  {"id": "temp-in", "type": "mqtt-in", "config": {...}, "wires": [["next-id"], ...], "uses": {...}}
- `id`: unique in the whole project (check `list_flows` / `get_flow`); letters, digits, - and _.
- `wires`: one list of target ids per output of the node (output 1 first). Wires stay inside the tab.
- `config`: the node's settings, as described by `get_node_type` (missing fields take their defaults).
- `x`, `y`: optional; nodes without a position are laid out left to right.
- `uses`: for nodes that need a server (an MQTT broker...): {slot: server node id}. The server node must be
  in the same tab: to reuse a server of the user's tabs, add a `server-ref` node with
  `config.server` = that server's id, and point `uses` at the server-ref.

Workflow: `list_node_types` -> `get_node_type` for the nodes you need -> `create_flow` -> `inject` a test
message -> `read_debug` to see what came out (add `debug` nodes where you want to look) -> `update_flow`
to fix it. Read the config errors and deploy errors returned by `create_flow` / `update_flow`.

Example, a flow that doubles a number every 5 seconds and shows it:
  [{"id": "tick", "type": "inject", "config": {"payload": "21", "repeat": "interval", "interval": 5},
    "wires": [["double"]]},
   {"id": "double", "type": "function",
    "config": {"code": "def on_message(msg, send):\\n    msg['payload'] *= 2\\n    return msg\\n"},
    "wires": [["show"]]},
   {"id": "show", "type": "debug"}]
"""

MAX_DEBUG = 200


def build_mcp(
    workspace: AiWorkspace,
    runtime: Runtime,
    registry: Registry,
    current: Callable[[], ApiFlows],
) -> MCPServer:
    mcp: MCPServer = MCPServer("BlueNode", instructions=INSTRUCTIONS)
    # every tool is async: the SDK runs sync tools in a worker thread, and the runtime belongs to its loop

    def tab_of(node_id: str) -> str | None:
        for tab in current().tabs:
            if any(n.id == node_id for n in tab.nodes):
                return tab.id
        return None

    def result(res: ChangeResult) -> dict[str, Any]:
        return {
            "tab_id": res.tab_id,
            "change_id": res.change_id,
            "deploy_errors": res.errors,
            "config_errors": res.field_errors,
            "ok": not res.errors and not any(res.field_errors.values()),
        }

    @mcp.tool()
    async def list_node_types() -> list[dict[str, Any]]:
        """Every node type you can use: type, label, category, description, number of inputs and outputs.

        Call get_node_type for the help and the settings of the ones you need.
        """
        keys = ("type", "label", "category", "description", "inputs", "outputs")
        return [{k: d.get(k) for k in keys} for d in registry.describe()]

    @mcp.tool()
    async def get_node_type(type: str) -> dict[str, Any]:
        """The help (markdown) and the settings (JSON schema of `config`) of one node type."""
        found = next((d for d in registry.describe() if d["type"] == type), None)
        if found is None:
            raise ToolError(f"unknown node type {type!r}: see list_node_types")
        return {
            "type": type,
            "help": found.get("help", ""),
            "config_schema": found.get("config", {}),
            "inputs": found.get("inputs"),
            "outputs": found.get("outputs"),
            "output_labels": found.get("outputLabels"),
        }

    @mcp.tool()
    async def list_flows() -> dict[str, Any]:
        """Every tab of the project (owner "ai": yours, which you may change), and the subflows usable as nodes."""
        flows = current()
        return {
            "tabs": [{"id": t.id, "label": t.label, "owner": t.owner, "nodes": len(t.nodes)} for t in flows.tabs],
            "subflows": [{"type": f"subflow:{s.id}", "label": s.label, "description": s.description} for s in flows.subflows],
        }

    @mcp.tool()
    async def get_flow(tab_id: str) -> dict[str, Any]:
        """The nodes of one tab (any tab), in the shape create_flow and update_flow take."""
        tab = next((t for t in current().tabs if t.id == tab_id), None)
        if tab is None:
            raise ToolError(f"no tab {tab_id!r}: see list_flows")
        nodes = from_api_tab(tab)
        if tab.owner != "ai":  # the user's secrets stay with the user
            nodes = mask_secrets(nodes, registry)
        return {"id": tab.id, "label": tab.label, "owner": tab.owner, "nodes": nodes}

    @mcp.tool()
    async def validate_node(type: str, config: dict[str, Any]) -> dict[str, Any]:
        """Check the settings of one node before using it: the errors, empty when they are fine."""
        cls = registry.get(type)
        if cls is None:
            raise ToolError(f"unknown node type {type!r}: see list_node_types")
        return {"errors": validate_config(cls, config, skip_placeholders=True)}

    @mcp.tool()
    async def create_flow(label: str, nodes: list[dict[str, Any]]) -> dict[str, Any]:
        """Create one of your tabs with these nodes, and deploy it: it runs at once.

        Returns its tab_id, and the config / deploy errors per node id (ok is true when there are none).
        """
        try:
            return result(await workspace.create(label, nodes))
        except AiError as exc:
            raise ToolError(str(exc)) from exc

    @mcp.tool()
    async def update_flow(tab_id: str, nodes: list[dict[str, Any]], label: str | None = None) -> dict[str, Any]:
        """Replace the whole content of one of your tabs (and its label, if given), and deploy it."""
        try:
            return result(await workspace.update(tab_id, nodes, label))
        except AiError as exc:
            raise ToolError(str(exc)) from exc

    @mcp.tool()
    async def delete_flow(tab_id: str) -> dict[str, Any]:
        """Delete one of your tabs (it stops running)."""
        try:
            return result(await workspace.delete(tab_id))
        except AiError as exc:
            raise ToolError(str(exc)) from exc

    @mcp.tool()
    async def inject(node_id: str, payload: Any = None) -> dict[str, Any]:
        """Trigger a node of one of your tabs: an inject node fires as if its button was pressed; any other
        node receives a message {"payload": payload}. Then call read_debug to see what came out."""
        tab_id = tab_of(node_id)
        if tab_id is None:
            raise ToolError(f"no node {node_id!r}: see get_flow")
        try:
            workspace.ai_tab(tab_id)
        except AiError as exc:
            raise ToolError(f"node {node_id!r} is in a tab of the user: you can only trigger nodes of your tabs") from exc
        node = runtime.nodes.get(node_id)
        msg = None if node is not None and node.type == "inject" else {"payload": payload}
        if not runtime.inject(node_id, msg):
            raise ToolError(f"node {node_id!r} is not running: check the deploy errors of the flow")
        return {"ok": True}

    @mcp.tool()
    async def read_debug(tab_id: str | None = None, limit: int = 50, since: int | None = None) -> dict[str, Any]:
        """The latest console entries (debug node output and errors), oldest first, of one tab or of all;
        pass the last entry's id as `since` next time to get only the newer ones. Also the current status
        shown under each node."""
        limit = max(1, min(int(limit), MAX_DEBUG))
        entries = [
            e
            for e in runtime.debug_log
            if e["kind"] in ("debug", "error")
            and (tab_id is None or e["tabId"] == tab_id)
            and (since is None or e["id"] > since)
        ][-limit:]
        nodes = None
        if tab_id is not None:
            tab = next((t for t in current().tabs if t.id == tab_id), None)
            nodes = {n.id for n in tab.nodes} if tab else set()
        return {
            "entries": [
                {
                    "id": e["id"],
                    "time": e["time"],
                    "node": {"id": e["nodeId"], "name": e["nodeName"], "type": e["nodeType"]},
                    "tab": e["tabId"],
                    "kind": e["kind"],
                    "value": e["value"],
                }
                for e in entries
            ],
            "statuses": {k: v for k, v in runtime.statuses.items() if nodes is None or k in nodes},
        }

    return mcp
