"""Packs in the Node Studio (studio/service.py): a pack is a folder nodes/packs/<pack>/ of node files.

The pack is written by hand in tmp_path, then loaded by create_app at startup.
"""

from __future__ import annotations

import textwrap
from pathlib import Path

from fastapi.testclient import TestClient

from bluenode.registry import default_registry
from bluenode.server import create_app

PACK_NODE = textwrap.dedent(
    '''
    from bluenode.node import Node

    class DemoNode(Node):
        """A node of the demo pack."""
        type = "demo-pack-node"
        label = "Demo pack node"

        async def on_message(self, msg, send):
            await send(msg)
    '''
).lstrip("\n")


def test_pack_files_load_with_source_pack_and_unload(tmp_path: Path) -> None:
    pack = tmp_path / "nodes" / "packs" / "demo"
    pack.mkdir(parents=True)
    (pack / "demo_node.py").write_text(PACK_NODE)
    (pack / "README.md").write_text("not a node file: ignored")
    (pack / "tests").mkdir()
    (pack / "tests" / "test_demo_node.py").write_text("# sub-folders are not pack nodes\n")

    registry = default_registry()
    app = create_app(tmp_path, registry=registry)
    with TestClient(app) as client:
        studio = app.state.studio
        assert studio.pack_names() == ["demo"]
        assert studio.pack_files("demo") == ["demo_node"]
        assert studio.loaded["packs/demo/demo_node"] == ["demo-pack-node"]
        assert studio.pack_of("demo-pack-node") == "demo"
        assert studio.problems["packs/demo/demo_node"] == []

        node = next(t for t in client.get("/api/node-types").json() if t["type"] == "demo-pack-node")
        assert node["source"] == "pack"
        assert node["pack"] == "demo"
        assert "pack" not in next(t for t in client.get("/api/node-types").json() if t["type"] == "debug")

        studio.unload_pack("demo")
        assert "demo-pack-node" not in registry
        assert studio.loaded == {}
        assert (pack / "demo_node.py").exists()  # unloading keeps the files

        studio.load_pack("demo")
        assert registry.source("demo-pack-node") == "pack"
        assert studio.pack_of("demo-pack-node") == "demo"
