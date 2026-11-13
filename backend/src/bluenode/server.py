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
from .studio import templates as studio_templates
from .studio.service import Studio, StudioError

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


class StudioCode(BaseModel):
    code: str


class StudioRun(BaseModel):
    code: str
    type: str | None = None
    config: dict[str, Any] = Field(default_factory=dict)
    steps: list[dict[str, Any]] = Field(default_factory=list)
    timeout: float = Field(default=10, gt=0, le=60)


class StudioNew(BaseModel):
    name: str
    template: str = "transform"


class StudioCases(BaseModel):
    cases: list[dict[str, Any]]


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
    studio = Studio(project_dir, registry, runtime.bus)

    @asynccontextmanager
    async def lifespan(app: FastAPI):  # noqa: ANN202
        studio.load_all()  # project nodes must exist before the flows that use them start
        await runtime.deploy(project.load_flows())
        yield
        await runtime.stop()

    app = FastAPI(title="BlueNode", version=__version__, lifespan=lifespan)
    app.state.runtime = runtime
    app.state.project = project
    app.state.studio = studio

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

    # ---- Node Studio -------------------------------------------------------
    def studio_call(fn, *args):  # noqa: ANN001, ANN202
        try:
            return fn(*args)
        except StudioError as exc:
            raise HTTPException(400, str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(404, f"no node file {exc}") from exc

    @app.get("/api/studio/templates")
    async def studio_list_templates() -> list[dict[str, str]]:
        return [{k: t[k] for k in ("id", "label", "description")} for t in studio_templates.TEMPLATES]

    @app.get("/api/studio/nodes")
    async def studio_list() -> list[dict[str, Any]]:
        return studio.list()

    @app.post("/api/studio/nodes")
    async def studio_create(data: StudioNew) -> dict[str, Any]:
        path = studio_call(studio.path, data.name)
        if path.exists():
            raise HTTPException(409, f"nodes/{data.name}.py already exists")
        code = studio_templates.render(data.template, data.name)
        report = await studio.save(data.name, code)
        return {"name": data.name, "code": code, "report": report}

    @app.get("/api/studio/nodes/{name}")
    async def studio_get(name: str) -> dict[str, Any]:
        code = studio_call(studio.read, name)
        return {"name": name, "code": code, "cases": studio.load_cases(name)}

    @app.put("/api/studio/nodes/{name}")
    async def studio_save(name: str, data: StudioCode) -> dict[str, Any]:
        studio_call(studio.path, name)
        return await studio.save(name, data.code)

    @app.delete("/api/studio/nodes/{name}")
    async def studio_delete(name: str) -> dict[str, Any]:
        studio_call(studio.path, name)
        studio.delete(name)
        return {"ok": True}

    @app.post("/api/studio/nodes/{name}/validate")
    async def studio_validate(name: str, data: StudioCode) -> dict[str, Any]:
        studio_call(studio.path, name)
        return await studio.validate(name, data.code)

    @app.post("/api/studio/nodes/{name}/run")
    async def studio_run(name: str, data: StudioRun) -> dict[str, Any]:
        studio_call(studio.path, name)
        return await studio.run(name, data.code, data.type, data.config, data.steps, data.timeout)

    @app.put("/api/studio/nodes/{name}/cases")
    async def studio_save_cases(name: str, data: StudioCases) -> dict[str, Any]:
        target = studio_call(studio.save_cases, name, data.cases)
        return {"ok": True, "pytest": str(target.relative_to(project_dir)) if target else None}

    @app.post("/api/studio/nodes/{name}/cases/run")
    async def studio_run_cases(name: str, data: StudioCode) -> list[dict[str, Any]]:
        studio_call(studio.path, name)
        return await studio.run_cases(name, data.code)

    @app.get("/api/studio/nodes/{name}/export")
    async def studio_export(name: str) -> Response:
        blob = studio_call(studio.export_plugin, name)
        return Response(
            blob,
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="bluenode-{name.replace("_", "-")}.zip"'},
        )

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
