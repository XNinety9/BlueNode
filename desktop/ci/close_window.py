"""Windows: close a process's BlueNode window as its close button does (WM_CLOSE), for the CI smoke tests.

    python desktop/ci/close_window.py <windows pid> [timeout seconds]

Waits for a visible top-level window of that process whose title starts with "BlueNode", lists every
top-level window of the process (handle, visible, class, title) and posts WM_CLOSE to that one.
Exit 1 when no such window appeared in time.
"""

from __future__ import annotations

import ctypes
import sys
import time
from ctypes import wintypes

WM_CLOSE = 0x0010


def windows_of(pid: int) -> list[tuple[int, bool, str, str]]:
    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    found: list[tuple[int, bool, str, str]] = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd: int, _: int) -> bool:
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid:
            title = ctypes.create_unicode_buffer(256)
            cls = ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW(hwnd, title, 256)
            user32.GetClassNameW(hwnd, cls, 256)
            found.append((hwnd, bool(user32.IsWindowVisible(hwnd)), cls.value, title.value))
        return True

    user32.EnumWindows(visit, 0)
    return found


def main(argv: list[str]) -> int:
    pid = int(argv[0])
    deadline = time.monotonic() + (float(argv[1]) if len(argv) > 1 else 60)
    while True:
        wins = windows_of(pid)
        target = next((w for w in wins if w[1] and w[3].startswith("BlueNode")), None)
        if target or time.monotonic() > deadline:
            break
        time.sleep(1)
    for hwnd, visible, cls, title in wins:
        print(f"  window {hwnd} visible={visible} class={cls!r} title={title!r}")
    if not target:
        print(f"no visible BlueNode window for process {pid}")
        return 1
    ctypes.windll.user32.PostMessageW(target[0], WM_CLOSE, 0, 0)  # type: ignore[attr-defined]
    print(f"WM_CLOSE sent to {target[3]!r}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
