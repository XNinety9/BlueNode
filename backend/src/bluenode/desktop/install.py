"""Linux: install the app's .desktop entry and icon for the current user.

It puts BlueNode in the application launcher, and gives it a stable app id
(`dev.bluenode.BlueNode`) for the desktop portals: global shortcuts are then named
`dev.bluenode.BlueNode:<shortcut>` whatever started the app.
"""

from __future__ import annotations

import logging
import os
import shlex
import shutil
import sys
from pathlib import Path

from .system import APP_ID

log = logging.getLogger("bluenode.desktop")


def xdg_data_home() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")


def launch_command() -> list[str]:
    """How to start this very app again: the frozen binary, or the `bluenode-desktop` script."""
    if getattr(sys, "frozen", False):
        return [sys.executable]
    script = Path(sys.argv[0]).resolve() if sys.argv and sys.argv[0] else None
    if script and script.name == "bluenode-desktop" and script.exists():
        return [str(script)]
    return [sys.executable, "-m", "bluenode.desktop"]


def desktop_entry(command: list[str], icon: str) -> str:
    return "\n".join(
        [
            "[Desktop Entry]",
            "Type=Application",
            "Name=BlueNode",
            "GenericName=Flow-based automation",
            "Comment=Visual flows for IoT and automation, in Python",
            f"Exec={shlex.join(command)}",
            f"Icon={icon}",
            "Terminal=false",
            "Categories=Development;Utility;",
            "StartupNotify=true",
            f"StartupWMClass={APP_ID}",
            "",
        ]
    )


def install_desktop_entry(icon: Path | None, base: Path | None = None) -> Path | None:
    """Write (or refresh) the entry; returns its path, or None when nothing was needed or possible."""
    if not sys.platform.startswith("linux"):
        return None
    base = base or xdg_data_home()
    entry = base / "applications" / f"{APP_ID}.desktop"
    icon_name = "bluenode"
    try:
        if icon and icon.exists():
            target = base / "icons" / "hicolor" / "512x512" / "apps" / f"{APP_ID}.png"
            if not target.exists() or target.read_bytes() != icon.read_bytes():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(icon, target)
            icon_name = APP_ID
        content = desktop_entry(launch_command(), icon_name)
        if entry.exists() and entry.read_text() == content:
            return None
        entry.parent.mkdir(parents=True, exist_ok=True)
        entry.write_text(content)
    except OSError as e:
        log.info("could not install the desktop entry: %s", e)
        return None
    log.info("installed %s", entry)
    return entry
