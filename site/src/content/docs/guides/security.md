---
title: Security and access
description: Who can reach BlueNode, what protects it, and how to put it behind a reverse proxy.
---

**BlueNode has no login yet.** Whoever can reach its port can see, change and run your flows — and a flow
can run commands and read files on the machine. Treat access to BlueNode like access to the machine.

## Keep it on a network you trust

- At home, keep port 1890 on your local network; do not forward it from your router.
- To reach it from outside, use a VPN, or a reverse proxy that asks for a password (Caddy, nginx,
  Traefik…).
- The desktop app listens on your computer only, unless you start it with `--lan`.

## What is built in

- **Other websites cannot drive your BlueNode.** Requests to its API and WebSocket that come from another
  website are refused, so a page you visit cannot reach the BlueNode on your machine. Behind a reverse proxy
  that changes the `Host` header, list the public address:
  `BLUENODE_ALLOWED_ORIGINS=https://home.example.org`.
- **The MCP server** at `/mcp` gets the same protection. Set `BLUENODE_MCP_TOKEN` to also require a token
  from AI clients — see [AI and MCP](/BlueNode/guides/ai-mcp/).
- **Custom widgets run in an isolated frame**: they cannot read your session, call BlueNode's API or load
  anything from the network. See [Widgets](/BlueNode/nodes/widgets/).
- **Secrets stay out of the flow files**: passwords and secret variables go to `secrets.yaml` (mode 600,
  left out of git).
- **Saves are atomic**: a power cut during a save leaves the previous version of the file.

Endpoints you create yourself with **HTTP in** and **WebSocket** nodes are yours: they stay open to other
sites, as you would expect of an API.

## Nodes and packs run with BlueNode's rights

A node — yours, one installed from a file, or a pack from git — is Python code that runs on the server with
the server's rights. Before any install or update, BlueNode shows you the code: install only what you
trust. The same goes for custom widgets.
