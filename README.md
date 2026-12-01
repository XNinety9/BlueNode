# BlueNode

![BlueNode — visual flows, Python inside](docs/assets/bluenode-banner.svg)

**Flow-based programming, in Python.** Wire nodes in a modern editor, watch them live on a built-in
dashboard, write your own nodes in Python — or ask an AI to build the flow for you. Made for home
automation and MQTT, ready for anything.

- **A modern editor** — drag, wire, deploy; a live console, statuses on every node, `Ctrl+K` for any command.
- **100 % Python** — the runtime and your nodes; settings declared with Pydantic, forms generated.
- **Node Studio, built in** — write, preview and test a node without leaving BlueNode.
- **Dashboard, built in** — gauges, controls, custom HTML widgets, and one Chart node for 24 kinds of charts.
- **MCP server, built in** — an AI client builds, deploys and tests flows in its own tabs, every change undoable.

Coming from Node-RED? Your flows import, and `msg.payload` is still `msg["payload"]`.

## Quick start

```bash
docker run -p 1890:1890 -v bluenode-data:/data ghcr.io/xninety9/bluenode
```

Then open `http://localhost:1890`. Without Docker (Python ≥ 3.13 with [uv](https://docs.astral.sh/uv/),
Node.js ≥ 20):

```bash
cd frontend && npm install && npm run build && cd ..
cd backend && uv run bluenode run ~/my-home
```

Or install the **desktop app** — Linux (AppImage), Windows (installer), macOS — from the
[latest release](https://github.com/XNinety9/BlueNode/releases/latest).

BlueNode has no login yet: keep it on a network you trust
([Security and access](https://xninety9.github.io/BlueNode/guides/security/)).

## Documentation

**[xninety9.github.io/BlueNode](https://xninety9.github.io/BlueNode/)**

- [Install](https://xninety9.github.io/BlueNode/getting-started/install/) and
  [your first flow](https://xninety9.github.io/BlueNode/getting-started/first-flow/)
- [Guides](https://xninety9.github.io/BlueNode/guides/dashboard/): dashboard, charts, subflows, variables,
  server nodes, Apple Home, AI and MCP, coming from Node-RED
- [Writing nodes](https://xninety9.github.io/BlueNode/nodes/node-studio/) and the
  [Node API](https://xninety9.github.io/BlueNode/nodes/node-api/)
- [Node reference](https://xninety9.github.io/BlueNode/reference/) — every built-in node, generated from the code
- [Contributing](https://xninety9.github.io/BlueNode/contributing/architecture/): architecture, tests, git flow

The site's sources are in [`site/`](site/).

## Contributing

Work happens on `feature/*` branches from `develop`; open pull requests against `develop`.

```bash
cd backend && uv run pytest        # the runtime and every node
cd frontend && npm run check       # type-check the UI
```

More in [Running the tests](https://xninety9.github.io/BlueNode/contributing/tests/).

## License

[Apache License 2.0](LICENSE). Redistributions and forks must keep the [NOTICE](NOTICE) file, which credits
the original project.
