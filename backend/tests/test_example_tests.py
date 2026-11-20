"""The project examples/tests checks the nodes end to end: every check of its flows must pass.

Each check is a small flow that runs once at deploy: an inject, the node(s) under test, a Function
comparing the result with what is expected (status "as expected" when it matches) and a Light on the
"Tests" dashboard page. Open the project to see them: `bluenode run ../examples/tests`.
"""

import asyncio
import shutil
import socket
from pathlib import Path

from bluenode.registry import default_registry
from bluenode.server import create_app

PROJECT = Path(__file__).resolve().parents[2] / "examples" / "tests"


def _can_ping() -> bool:
    """Ping uses unprivileged ICMP sockets: some machines (containers, CI) do not allow them."""
    try:
        socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_ICMP).close()
    except OSError:
        return False
    return True


async def test_every_check_of_the_test_project_passes(tmp_path: Path) -> None:
    project = tmp_path / "tests"
    shutil.copytree(PROJECT, project)  # the app saves the project: keep the repository's copy as it is
    app = create_app(project, registry=default_registry())
    async with app.router.lifespan_context(app):
        rt = app.state.runtime
        checks = sorted(n.id for n in rt.nodes.values() if n.type == "function" and n.id.endswith("-check"))
        if not _can_ping():
            checks = [c for c in checks if not c.startswith("ping-")]
        assert len(checks) >= 20, checks

        for _ in range(50):  # the slowest checks: a delay of 0.3 s, a ping timeout of 0.5 s
            await asyncio.sleep(0.1)
            if all((rt.statuses.get(c) or {}).get("text") == "as expected" for c in checks):
                break
        failed = {c: rt.statuses.get(c) for c in checks if (rt.statuses.get(c) or {}).get("text") != "as expected"}
        assert failed == {}
