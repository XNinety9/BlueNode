---
title: Install
description: Run BlueNode with Docker, from source, or as a desktop app.
---

BlueNode is one program: a Python runtime that runs your flows and serves the editor, the dashboard and
the MCP server on one port, **1890**. Pick the way to run it that suits you.

## With Docker (recommended)

```bash
docker run -p 1890:1890 -v bluenode-data:/data ghcr.io/xninety9/bluenode
```

Open `http://localhost:1890`. The image runs on `amd64` and `arm64` (a 64-bit Raspberry Pi works).

Your project — flows, dashboard layout, your own nodes — lives in `/data`. The `-v bluenode-data:/data`
part keeps it in a Docker volume, so it survives updates. To keep it in a folder you can see and back up,
mount that folder instead:

```bash
docker run -p 1890:1890 -v "$PWD/my-home:/data" ghcr.io/xninety9/bluenode
```

:::note
BlueNode runs as user `1000` in the container: the folder must be writable by that user.
:::

Useful options, passed with `-e NAME=value`:

| Variable | What it does |
| --- | --- |
| `BLUENODE_EXAMPLE=1` | Fills an empty project with the example home-automation project. |
| `MQTT_BROKER=host:port` | Read by the example's MQTT nodes (`${MQTT_BROKER:-localhost:1883}`); use the same `${…}` in your own settings. |
| `BLUENODE_PORT` | The port BlueNode listens on inside the container. Default `1890`. |
| `BLUENODE_ALLOWED_ORIGINS` | The public address when BlueNode sits behind a reverse proxy. See [Security and access](/BlueNode/guides/security/). |
| `BLUENODE_MCP_TOKEN` | A token AI clients must send. See [AI and MCP](/BlueNode/guides/ai-mcp/). |

To update: `docker pull ghcr.io/xninety9/bluenode` and start the container again. Each release also has
its own tag (`ghcr.io/xninety9/bluenode:0.4.0`) if you prefer to choose when you upgrade.

## With Docker Compose, MQTT broker included

The repository has a Compose file that starts BlueNode with a [Mosquitto](https://mosquitto.org/) broker,
and the example project:

```bash
git clone https://github.com/XNinety9/BlueNode.git
cd BlueNode
docker compose up --build
```

BlueNode is on `http://localhost:1890`, the broker on port **1883**.

**Apple Home.** To pair BlueNode with the Home app (HomeKit and Matter), BlueNode must be on your
network directly, not behind Docker's bridge. Add the override file:

```bash
docker compose -f docker-compose.yml -f docker-compose.apple-home.yml up --build
```

More in [Apple Home](/BlueNode/guides/apple-home/).

## Without Docker

You need **Python 3.13** or later with [uv](https://docs.astral.sh/uv/), and **Node.js 20** or later
to build the interface once.

```bash
git clone https://github.com/XNinety9/BlueNode.git
cd BlueNode/frontend && npm install && npm run build && cd ..
cd backend && uv run bluenode run ~/my-home
```

`bluenode run` takes the project folder; an empty or new folder becomes a new project. Options:
`--port` (default 1890, or `BLUENODE_PORT`), `--host` (default `0.0.0.0`: every network interface).
To try the example project: `uv run bluenode run ../examples/home`.

## Desktop app (experimental)

The same BlueNode in its own window, with no Docker and no browser. It listens on your computer only,
keeps running in the system tray when you close the window, and adds a **Desktop** category to the
palette: global shortcuts, notifications, clipboard, media control, idle and power events…

- **macOS (Intel)**: download `BlueNode-macos-x86_64.zip` from the
  [latest release](https://github.com/XNinety9/BlueNode/releases/latest).
- **Linux and other systems**: run it from a clone of the repository:

  ```bash
  cd frontend && npm run build && cd ..
  cd backend && uv sync --extra desktop
  uv run bluenode-desktop            # your own project, in your user data folder
  uv run bluenode-desktop ~/my-home  # or any project folder
  ```

The desktop app is experimental: expect rough edges, and tell us about them in the
[issues](https://github.com/XNinety9/BlueNode/issues).

## Before you open it to your network

BlueNode has no login yet: anyone who can reach port 1890 can change and run your flows. Keep it on a
network you trust, or behind a reverse proxy that asks for a password. Read
[Security and access](/BlueNode/guides/security/) before you expose it.

**Next:** [build your first flow](/BlueNode/getting-started/first-flow/).
