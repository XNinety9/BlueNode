"""The palette keeps git previews in the system's temporary folder: in tests, a folder of the test's own."""

import tempfile
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def _own_temp_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = tmp_path / "system-tmp"
    folder.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(folder))
