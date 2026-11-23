"""The palette keeps git previews in the system's temporary folder: in tests, a folder of the test's own."""

import tempfile
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def _own_temp_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = tmp_path / "system-tmp"
    folder.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(folder))


def make_dist_info(folder: Path, name: str, version: str) -> None:
    """A minimal installed distribution in `folder` (what importlib.metadata reads)."""
    info = folder / f"{name.replace('-', '_')}-{version}.dist-info"
    info.mkdir(parents=True, exist_ok=True)
    (info / "METADATA").write_text(f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n")
