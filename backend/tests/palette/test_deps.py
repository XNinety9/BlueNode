"""A pack's Python dependencies (palette/deps.py)."""

from __future__ import annotations

import importlib.util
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


# ---- the installer


async def test_install_into_target(tmp_path, wheelhouse) -> None:
    target = tmp_path / "t"
    await deps.install(["demo-dep==1.0"], target, [])
    assert (target / "demo_dep" / "__init__.py").exists()
    assert deps.installed_hash(target) == deps.requirements_hash(["demo-dep==1.0"])


async def test_install_nothing_creates_nothing(tmp_path) -> None:
    await deps.install([], tmp_path / "t", [])
    assert not (tmp_path / "t").exists()


async def test_install_unknown_package_is_deps_error(tmp_path, wheelhouse) -> None:
    with pytest.raises(deps.DepsError):
        await deps.install(["no-such-package-xyz"], tmp_path / "t", [])


async def test_conflict_with_constraints_is_deps_error(tmp_path, wheelhouse) -> None:
    other = tmp_path / "other"
    make_dist_info(other, "demo-dep", "1.0")
    with pytest.raises(deps.DepsError):
        await deps.install(["demo-dep==2.0"], tmp_path / "t", [other])


async def test_pip_fallback_when_uv_missing(tmp_path, wheelhouse, monkeypatch) -> None:
    monkeypatch.setattr(deps.shutil, "which", lambda _name: None)
    if importlib.util.find_spec("pip") is None:
        with pytest.raises(deps.DepsUnavailable):
            deps.installer_command(tmp_path, tmp_path / "r", tmp_path / "c")
        return
    assert deps.installer_command(tmp_path, tmp_path / "r", tmp_path / "c")[:3] == [sys.executable, "-m", "pip"]
    await deps.install(["demo-dep==1.0"], tmp_path / "t", [])
    assert (tmp_path / "t" / "demo_dep").is_dir()


def test_uv_command(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(deps.shutil, "which", lambda _name: "/usr/bin/uv")
    cmd = deps.installer_command(tmp_path / "t", tmp_path / "r", tmp_path / "c")
    assert cmd[:3] == ["/usr/bin/uv", "pip", "install"]
    assert {"--target", "--only-binary", ":all:", "--python", sys.executable, "-c", "-r"} <= set(cmd)


def test_no_installer_is_unavailable(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(deps.shutil, "which", lambda _name: None)
    monkeypatch.setattr(deps.importlib.util, "find_spec", lambda _name: None)
    with pytest.raises(deps.DepsUnavailable, match="uv or pip"):
        deps.installer_command(tmp_path, tmp_path / "r", tmp_path / "c")


def test_frozen_is_unavailable(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    with pytest.raises(deps.DepsUnavailable, match="standalone"):
        deps.installer_command(tmp_path, tmp_path / "r", tmp_path / "c")


def test_constraints_ignore_packs_deps_on_sys_path(tmp_path, monkeypatch) -> None:
    folder = tmp_path / "nodes" / "packs" / ".deps" / "demo" / "tag"
    make_dist_info(folder, "demo-dep", "1.0")
    monkeypatch.setattr(sys, "path", [*sys.path, str(folder)])
    assert "demo-dep" not in constraints([])  # a pack's own old version must not pin its update
