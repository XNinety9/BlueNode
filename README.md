# BlueNode

A modern take on Node-RED: wire nodes together in a visual editor, in **Python**,
with a **native dashboard**. Specification (in French): [docs/cahier-des-charges.md](docs/cahier-des-charges.md).

## Run it with Docker

```bash
docker compose up --build      # BlueNode + a Mosquitto broker → http://localhost:1890
```

The project lives in the `bluenode-data` volume (seeded with the example on first start,
`BLUENODE_EXAMPLE=1`). To use your own folder instead, mount it on `/data`:

```bash
docker build -t bluenode .
docker run -p 1890:1890 -v "$PWD/my-project:/data" -e MQTT_BROKER=192.168.1.10:1883 bluenode
```

Node configs can reference environment variables: `${MQTT_BROKER:-localhost:1883}`
(resolved when the node starts; the project keeps the placeholder).

## Run it without Docker

Requirements: Python ≥ 3.13 with [uv](https://docs.astral.sh/uv/), Node.js ≥ 20.

```bash
# 1. build the UI once (the runtime serves it)
cd frontend && npm install && npm run build && cd ..

# 2. start the runtime on the example project
cd backend && uv run bluenode run ../examples/home
# → http://localhost:1890
```

### Developing the UI

Run the runtime as above, then in another terminal:

```bash
cd frontend && npm run dev   # http://localhost:5173 — API calls are proxied to :1890
```

### Tests

```bash
cd backend && uv run pytest        # runtime + every node (see backend/tests/README.md)
cd frontend && npm run check       # type-check the UI
```

## Writing a node

```python
from pydantic import Field
from bluenode.node import Node

class Multiply(Node):
    """Multiplies the payload."""
    type = "multiply"
    label = "Multiply"
    category = "logic"
    icon = "x"                      # any lucide icon name

    class Config(Node.Config):      # → the editor's form is generated from this
        factor: float = Field(default=2.0, title="Factor")

    async def on_message(self, msg, send):
        msg["payload"] *= self.config.factor
        await send(msg)
```

Package it with an entry point and `pip install` it — the runtime discovers it:

```toml
[project.entry-points."bluenode.nodes"]
my_nodes = "my_nodes"   # a module exposing NODES = [Multiply]
```

## Layout

| Path | Content |
| --- | --- |
| `backend/src/bluenode/` | Runtime: `node.py` (Node API), `runtime.py` (routing, deploy), `server.py` (REST + WebSocket), `project.py` (YAML project folder), `nodes/` (built-in nodes) |
| `backend/tests/` | Tests — every node is tested against the checklist in `tests/README.md` |
| `frontend/` | Editor + dashboard (Svelte 5, Svelte Flow) |
| `examples/home/` | Example project (flows as YAML, function code as `.py`) |
| `docs/` | Specification |
