"""A pack's Python dependencies (palette/deps.py)."""

from __future__ import annotations

import re
import sys

import pytest

from bluenode.palette import deps
from bluenode.palette.deps import constraints, parse_requirements, platform_tag, requirements_hash

from .conftest import make_dist_info


def test_parse_accepts_names_specifiers_extras_markers() -> None:
    text = "# deps\nHAP-python>=4.9,<5\n\nzeroconf[async] ; python_version >= '3.12'\n"
    assert parse_requirements(text) == ["HAP-python<5,>=4.9", 'zeroconf[async]; python_version >= "3.12"']


@pytest.mark.parametrize("line", ["-r other.txt", "-e .", "--index-url https://x", "pkg @ https://x/p.whl", "./local", "not a req!"])
def test_parse_refuses(line: str) -> None:
    with pytest.raises(ValueError, match="line 2"):
        parse_requirements(f"ok-pkg\n{line}\n")


def test_hash_ignores_order() -> None:
    assert requirements_hash(["a", "b"]) == requirements_hash(["b", "a"]) != requirements_hash(["a"])


def test_platform_tag_shape() -> None:
    assert re.fullmatch(r"[a-z0-9_]+", platform_tag())
    assert platform_tag().startswith(sys.implementation.cache_tag.replace("-", "_"))


def test_constraints_pin_bluenode_env_and_other_packs(tmp_path) -> None:
    other = tmp_path / "other"
    make_dist_info(other, "demo-dep", "1.2.0")
    text = constraints([other])
    assert "pydantic==" in text and "demo-dep==1.2.0" in text


def test_installed_hash(tmp_path) -> None:
    assert deps.installed_hash(tmp_path) is None
    (tmp_path / deps.MARKER).write_text('{"hash": "abc"}')
    assert deps.installed_hash(tmp_path) == "abc"
    (tmp_path / deps.MARKER).write_text("not json")
    assert deps.installed_hash(tmp_path) is None


def test_deps_path(tmp_path) -> None:
    assert deps.deps_path(tmp_path, "demo") == tmp_path / ".deps" / "demo" / platform_tag()
    assert deps.deps_path(tmp_path, "demo", "x") == tmp_path / ".deps" / "demo" / "x"
