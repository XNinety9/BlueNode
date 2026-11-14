"""Entry script of the frozen desktop app (PyInstaller)."""

import multiprocessing

from bluenode.desktop import main

if __name__ == "__main__":
    multiprocessing.freeze_support()
    raise SystemExit(main())
