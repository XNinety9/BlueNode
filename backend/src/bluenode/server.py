"""HTTP/WebSocket server: REST API for the editor, live events, static UI."""

from __future__ import annotations

import asyncio
import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__
from .events import sanitize
from .project import Project
from .registry import Registry, default_registry
from .runtime import FlowDef, NodeDef, Runtime

log = logging.getLogger("bluenode.server")


# ---------------------------------------------------------------- API models
# The editor's view of a flow: nodes with a position, and edges between ports.


class ApiNode(BaseModel):
    id: str
    type: str
    x: float = 0
    y: float = 0
    config: dict[str, Any] = Field(default_factory=dict)


class ApiEdge(BaseModel):
    source: str
    output: int = 0
    target: str


class ApiTab(BaseModel):
    id: str
    label: str
    nodes: list[ApiNode] = Field(default_factory=list)
    edges: list[ApiEdge] = Field(default_factory=list)


class ApiFlows(BaseModel):
    tabs: list[ApiTab]


class WidgetInput(BaseModel):
    value: Any = None


def flows_to_api(flows: list[FlowDef]) -> ApiFlows:
    tabs = []
    for f in flows:
        nodes = [ApiNode(id=n.id, type=n.type, x=n.position[0], y=n.position[1], config=n.config) for n in f.nodes]
        edges = [
            ApiEdge(source=n.id, output=i, target=t) for n in f.nodes for i, targets in enumerate(n.wires) for t in targets
        ]
        tabs.append(ApiTab(id=f.id, label=f.label, nodes=nodes, edges=edges))
    return ApiFlows(tabs=tabs)


def api_to_flows(data: ApiFlows, registry: Registry) -> list[FlowDef]:
    flows = []
    for tab in data.tabs:
        ids = {n.id for n in tab.nodes}
        defs = []
        for n in tab.nodes:
            cls = registry.get(n.type)
            n_out = int(n.config.get("outputs", 0)) if cls and "outputs" in cls.Config.model_fields else 0
            n_out = max(n_out, cls.outputs if cls else 0)
            wires: list[list[str]] = [[] for _ in range(n_out)]
            for e in tab.edges:
                if e.source == n.id and e.target in ids:
                    while len(wires) <= e.output:
                        wires.append([])
                    if e.target not in wires[e.output]:
                        wires[e.output].append(e.target)
            defs.append(NodeDef(id=n.id, type=n.type, flow_id=tab.id, config=n.config, position=(n.x, n.y), wires=wires))
        flows.append(FlowDef(id=tab.id, label=tab.label, nodes=defs))
    return flows


# ----------------------------------------------------------------- the app


def create_app(project_dir: Path, ui_dir: Path | None = None, registry: Registry | None = None) -> FastAPI:
    registry = registry or default_registry()
    runtime = Runtime(registry)
    project = Project(project_dir, registry)

    @asynccontextmanager
    async def lifespan(app: FastAPI):  # noqa: ANN202
        await runtime.deploy(project.load_flows())
        yield
        await runtime.stop()

    app = FastAPI(title="BlueNode", version=__version__, lifespan=lifespan)
    app.state.runtime = runtime
    app.state.project = project

    # ---- user endpoints created by "HTTP in" nodes -------------------------
    @app.middleware("http")
    async def http_in_nodes(request: Request, call_next):  # noqa: ANN001, ANN202
        table = runtime.services.get("http")
        path = request.url.path
        node = table.match(request.method, path) if table and not path.startswith("/api/") else None
        if node is None:
            return await call_next(request)
        body = await request.body()
        ctype = request.headers.get("content-type", "")
        payload: Any
        if request.method == "GET":
            payload = dict(request.query_params)
        elif "json" in ctype:
            try:
                payload = json.loads(body or b"null")
            except ValueError:
                payload = body.decode(errors="replace")
        elif ctype.startswith("text/") or "form" in ctype:
            payload = body.decode(errors="replace")
        else:
            payload = body
        req = {
            "method": request.method,
            "path": path,
            "query": dict(request.query_params),
            "headers": dict(request.headers),
        }
        reply = await node.handle(req, payload)
        if isinstance(reply.body, bytes):
            return Response(reply.body, reply.status, reply.headers)
        if isinstance(reply.body, str):
            return Response(reply.body, reply.status, reply.headers, media_type="text/plain")
        return JSONResponse(sanitize(reply.body), reply.status, reply.headers)

    # ---- editor API --------------------------------------------------------
    @app.get("/api/info")
    async def info() -> dict[str, Any]:
        return {"name": project.name, "version": __version__, "rev": runtime.rev}

    @app.get("/api/node-types")
    async def node_types() -> list[dict[str, Any]]:
        return registry.describe()

    @app.get("/api/flows")
    async def get_flows() -> ApiFlows:
        return flows_to_api(runtime.flows)

    @app.put("/api/flows")
    async def deploy(data: ApiFlows) -> dict[str, Any]:
        flows = api_to_flows(data, registry)
        res = await runtime.deploy(flows)
        await asyncio.to_thread(project.save_flows, flows)
        return {"rev": runtime.rev, "started": res.started, "stopped": res.stopped, "errors": res.errors}

    @app.get("/api/dashboard")
    async def get_dashboard() -> dict[str, Any]:
        return project.load_dashboard()

    @app.put("/api/dashboard")
    async def put_dashboard(data: dict[str, Any]) -> dict[str, Any]:
        await asyncio.to_thread(project.save_dashboard, data)
        runtime.bus.emit({"t": "dashboard", "data": data})
        return {"ok": True}

    @app.post("/api/nodes/{node_id}/inject")
    async def inject(node_id: str) -> dict[str, Any]:
        if not runtime.inject(node_id):
            raise HTTPException(404, "node not running")
        return {"ok": True}

    @app.post("/api/widgets/{node_id}")
    async def widget(node_id: str, data: WidgetInput) -> dict[str, Any]:
        if not await runtime.widget_input(node_id, data.value):
            raise HTTPException(404, "node not running")
        return {"ok": True}

    @app.websocket("/api/ws")
    async def ws(socket: WebSocket) -> None:
        await socket.accept()
        queue = runtime.bus.subscribe()
        try:
            await socket.send_json(runtime.snapshot())
            while True:
                event = await queue.get()
                batch = [event]
                # coalesce bursts into one frame
                while not queue.empty() and len(batch) < 200:
                    batch.append(queue.get_nowait())
                await socket.send_json({"t": "batch", "events": batch})
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            runtime.bus.unsubscribe(queue)

    # ---- endpoints created by "WebSocket" nodes in server mode --------------
    @app.websocket("/{path:path}")
    async def ws_nodes(socket: WebSocket, path: str) -> None:
        table = runtime.services.get("ws")
        node = table.match(path) if table else None
        if node is None:
            await socket.close(code=4404)
            return
        await node.handle(socket)

    # ---- the editor/dashboard UI -------------------------------------------
    if ui_dir and (ui_dir / "index.html").exists():
        app.mount("/", StaticFiles(directory=ui_dir, html=True), name="ui")

    return app
