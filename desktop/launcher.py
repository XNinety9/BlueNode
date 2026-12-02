"""Entry script of the frozen desktop app (PyInstaller)."""

import logging
import multiprocessing
import os
import sys

from bluenode.desktop import main

if __name__ == "__main__":
    multiprocessing.freeze_support()
    code = main()
    # Everything is saved and the project lock released. Leave now: tearing down Qt WebEngine at
    # interpreter exit can hang (seen on Fedora), which would leave a process with no window behind.
    logging.shutdown()
    sys.stdout and sys.stdout.flush()
    sys.stderr and sys.stderr.flush()
    os._exit(code)
