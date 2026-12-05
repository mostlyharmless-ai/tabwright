"""Named sets: saved session/window/group/tabset documents in the XDG data dir."""

from __future__ import annotations

import os
from pathlib import Path

from tabwright import model


def library_dir() -> Path:
    base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
    d = base / "tabwright" / "library"
    d.mkdir(parents=True, exist_ok=True)
    return d


def save(name: str, node: model.Node) -> Path:
    path = library_dir() / f"{name}.json"
    path.write_text(model.dumps(node))
    return path


def load(name: str) -> model.Node:
    path = library_dir() / f"{name}.json"
    if not path.exists():
        raise SystemExit(f"no saved set named {name!r} in {library_dir()}")
    return model.loads(path.read_text())


def names() -> list[tuple[str, str]]:
    out = []
    for p in sorted(library_dir().glob("*.json")):
        out.append((p.stem, model.loads(p.read_text()).__class__.__name__.lower()))
    return out
