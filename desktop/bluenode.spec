# PyInstaller spec of the BlueNode desktop app.
# Build (from the repo root, UI built first):
#   cd frontend && npm run build && cd ..
#   uv run --project backend --extra desktop --with pyinstaller pyinstaller desktop/bluenode.spec
#   (macOS: add `--with pillow` so the PNG icon can be converted)
# Output: dist/BlueNode/ (one folder; start dist/BlueNode/BlueNode), plus dist/BlueNode.app on macOS

import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

ROOT = Path(SPECPATH).parent
UI = ROOT / "frontend" / "dist"
if not (UI / "index.html").exists():
    raise SystemExit("build the UI first: cd frontend && npm run build")

hidden = [
    *collect_submodules("bluenode"),  # nodes, studio worker, importers: imported dynamically
    *collect_submodules("uvicorn"),
]
if sys.platform == "darwin":
    hidden += ["webview.platforms.cocoa", *collect_submodules("pynput")]  # pynput picks its backend at runtime
elif sys.platform == "win32":
    hidden += ["webview.platforms.edgechromium", "webview.platforms.winforms", *collect_submodules("pynput")]
else:
    hidden += ["webview.platforms.qt", *collect_submodules("dbus_fast")]


a = Analysis(
    [str(ROOT / "desktop" / "launcher.py")],
    pathex=[str(ROOT / "backend" / "src")],
    datas=[
        (str(UI), "ui"),
        (str(ROOT / "backend" / "src" / "bluenode" / "assets"), "assets"),
    ],
    hiddenimports=hidden,
    excludes=["tkinter", "pytest", "hypothesis", "gi", "PyQt6.QtQuick", "PyQt6.QtQml", "PyQt6.QtDesigner"]
    + (["PyQt6", "qtpy"] if sys.platform != "linux" else []),
)


def wanted(dest: str) -> bool:
    """Drop the parts of Qt the app never uses (about 150 MB)."""
    d = dest.replace("\\", "/")
    if d.startswith("PyQt6/Qt6/translations/"):
        return d.endswith("/en-US.pak")  # WebEngine needs its default locale; Qt UI strings are unused
    if d.startswith("PyQt6/Qt6/qml/"):
        return False  # the window is QtWidgets, not QML
    if "platformthemes/libqgtk3" in d:
        return False  # would drag GTK in; Qt falls back to its own theme
    name = d.rsplit("/", 1)[-1]
    return not name.startswith(("libgtk-3", "libgdk-3", "libgdk_pixbuf"))


a.datas = [x for x in a.datas if wanted(x[0])]
a.binaries = [x for x in a.binaries if wanted(x[0])]
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="BlueNode",
    console=False,
    icon=str(ROOT / "backend" / "src" / "bluenode" / "assets" / "icon.png"),
)
coll = COLLECT(exe, a.binaries, a.datas, name="BlueNode")

if sys.platform == "darwin":
    from bluenode import __version__

    app = BUNDLE(
        coll,
        name="BlueNode.app",
        icon=str(ROOT / "backend" / "src" / "bluenode" / "assets" / "icon.png"),
        bundle_identifier="dev.bluenode.desktop",
        version=__version__,
        info_plist={
            "CFBundleDisplayName": "BlueNode",
            "NSHighResolutionCapable": True,
            "LSMinimumSystemVersion": "11.0",
            "NSRequiresAquaSystemAppearance": False,  # follow the system dark mode
        },
    )
