"""Project folder persistence — human-readable and git-friendly.

    my-project/
      bluenode.yaml          project settings + flow tab order
      dashboard.yaml         dashboard pages and widget placement
      flows/
        living.yaml          one file per flow tab
        living/
          t-fn.py            code fields (e.g. Function nodes) as real .py files
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

import yaml

from .registry import Registry
from .runtime import FlowDef, NodeDef

log = logging.getLogger("bluenode.project")

FILE_REF = "$file"
ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9_-]*$"  # ids become file names: no dots, no slashes
_ID_RE = re.compile(ID_PATTERN)


def safe_id(value: str) -> str:
    """Defence in depth: refuse an id that could escape the project folder."""
    if not _ID_RE.match(value) or len(value) > 80:
        raise ValueError(f"invalid id {value!r}: letters, digits, '-' and '_' only")
    return value


class _Dumper(yaml.SafeDumper):
    pass


def _str_presenter(dumper: yaml.SafeDumper, data: str) -> yaml.Node:
    style = "|" if "\n" in data else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", data, style=style)


_Dumper.add_representer(str, _str_presenter)


class _Inline(list):  # type: ignore[type-arg]
    """A list dumped in flow style: wires: [[a, b], [c]]"""


_Dumper.add_representer(
    _Inline, lambda d, data: d.represent_sequence("tag:yaml.org,2002:seq", data, flow_style=True)
)


def _dump(data: Any) -> str:
    return yaml.dump(data, Dumper=_Dumper, sort_keys=False, allow_unicode=True, width=100)


class Project:
    def __init__(self, root: Path, registry: Registry) -> None:
        self.root = root
        self.registry = registry
        self.flows_dir = root / "flows"

    # ------------------------------------------------------------------ flows

    def _settings(self) -> dict[str, Any]:
        f = self.root / "bluenode.yaml"
        return (yaml.safe_load(f.read_text()) or {}) if f.exists() else {}

    @property
    def name(self) -> str:
        return str(self._settings().get("name") or self.root.name)

    def load_flows(self) -> list[FlowDef]:
        order: list[str] = self._settings().get("flows") or []
        files = {p.stem: p for p in sorted(self.flows_dir.glob("*.yaml"))}
        ids = [i for i in order if i in files] + [i for i in files if i not in order]
        return [self._load_flow(files[i]) for i in ids]

    def _load_flow(self, path: Path) -> FlowDef:
        data = yaml.safe_load(path.read_text()) or {}
        flow = FlowDef(id=str(data.get("id", path.stem)), label=str(data.get("label", path.stem)))
        for n in data.get("nodes") or []:
            config = {k: self._resolve(v) for k, v in (n.get("config") or {}).items()}
            flow.nodes.append(
                NodeDef(
                    id=str(n["id"]),
                    type=str(n["type"]),
                    flow_id=flow.id,
                    config=config,
                    position=(float(n.get("x", 0)), float(n.get("y", 0))),
                    wires=[[str(t) for t in out] for out in (n.get("wires") or [])],
                )
            )
        return flow

    def _resolve(self, value: Any) -> Any:
        if isinstance(value, dict) and set(value) == {FILE_REF}:
            f = self.flows_dir / value[FILE_REF]
            return f.read_text() if f.exists() else ""
        return value

    def save_flows(self, flows: list[FlowDef]) -> None:
        self.flows_dir.mkdir(parents=True, exist_ok=True)
        keep: set[Path] = set()
        for flow in flows:
            safe_id(flow.id)
            nodes = []
            for n in flow.nodes:
                safe_id(n.id)
                config = {}
                defaults = self._defaults(n.type)
                for key, value in n.config.items():
                    if key in defaults and defaults[key] == value and not self._is_code(n.type, key):
                        continue  # keep files small: defaults are implied
                    if self._is_code(n.type, key) and isinstance(value, str):
                        rel = f"{flow.id}/{n.id}.py" if key == "code" else f"{flow.id}/{n.id}.{key}.py"
                        target = self.flows_dir / rel
                        target.parent.mkdir(parents=True, exist_ok=True)
                        if not target.exists() or target.read_text() != value:
                            target.write_text(value)
                        keep.add(target)
                        config[key] = {FILE_REF: rel}
                    else:
                        config[key] = value
                nodes.append(
                    {
                        "id": n.id,
                        "type": n.type,
                        "x": round(n.position[0]),
                        "y": round(n.position[1]),
                        "config": config,
                        "wires": _Inline(n.wires),
                    }
                )
            path = self.flows_dir / f"{flow.id}.yaml"
            path.write_text(_dump({"id": flow.id, "label": flow.label, "nodes": nodes}))
            keep.add(path)

        # remove files of deleted flows / nodes (only the ones we manage)
        for p in list(self.flows_dir.glob("*.yaml")) + list(self.flows_dir.glob("*/*.py")):
            if p not in keep:
                p.unlink()
        for d in self.flows_dir.iterdir():
            if d.is_dir() and not any(d.iterdir()):
                d.rmdir()

        settings = self._settings()
        settings["flows"] = [f.id for f in flows]
        (self.root / "bluenode.yaml").write_text(_dump(settings))

    def _defaults(self, type_: str) -> dict[str, Any]:
        cls = self.registry.get(type_)
        if cls is None:
            return {}
        return {k: f.default for k, f in cls.Config.model_fields.items() if not f.is_required()}

    def _is_code(self, type_: str, key: str) -> bool:
        cls = self.registry.get(type_)
        if cls is None:
            return False
        prop = cls.Config.model_json_schema().get("properties", {}).get(key, {})
        return prop.get("format") == "code"

    # -------------------------------------------------------------- dashboard

    def load_dashboard(self) -> dict[str, Any]:
        f = self.root / "dashboard.yaml"
        data = (yaml.safe_load(f.read_text()) or {}) if f.exists() else {}
        return {"pages": data.get("pages") or ["Home"], "layouts": data.get("layouts") or {}}

    def save_dashboard(self, data: dict[str, Any]) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / "dashboard.yaml").write_text(
            _dump({"pages": data.get("pages", []), "layouts": data.get("layouts", {})})
        )
