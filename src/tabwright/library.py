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


# What a live snapshot puts in `extra`. A named set is a template: with these kept, deploying it
# would move the still-open tabs they name instead of opening copies, and a stale `seen` list
# would let a push close tabs it never saw.
LIVE_KEYS = {"tabId", "groupId", "windowId", "focused", "seen", "live", "reconcile"}


def template(node: model.Node) -> model.Node:
    """A copy of ``node`` without live browser ids."""
    node = model.from_dict(model.to_dict(node))
    stack = [node]
    while stack:
        n = stack.pop()
        n.extra = {k: v for k, v in n.extra.items() if k not in LIVE_KEYS}
        if isinstance(n, model.Session):
            stack.extend(n.windows)
        elif isinstance(n, model.Window):
            stack.extend(n.items)
        elif isinstance(n, model.Group):
            stack.extend(n.tabs)
    return node


def exists(name: str) -> bool:
    return (library_dir() / f"{name}.json").exists()


def _staged(path: Path) -> Path:
    # beside the target, so the rename stays on one filesystem; not *.json, so never listed as a set
    return path.with_name(f".{path.name}.{os.getpid()}.tmp")


def write_files(changes: dict[Path, bytes | None]) -> None:
    """Give each file its bytes (None removes it), never writing over a file in place: every new
    content is first written in full to a staged file, and only then renamed over its target.
    If staging fails (a full disk, a quota), the staged files are removed and every target is
    exactly as it was; a half-written file can only ever be a staged one."""
    staged = {}
    try:
        for path, data in changes.items():
            if data is not None:
                tmp = _staged(path)
                staged[path] = tmp
                tmp.write_bytes(data)
    except OSError:
        for tmp in staged.values():
            tmp.unlink(missing_ok=True)
        raise
    for path, tmp in staged.items():
        os.replace(tmp, path)  # atomic: the target is the old bytes or the new, never a mixture
    for path, data in changes.items():
        if data is None:
            path.unlink(missing_ok=True)


def save(name: str, node: model.Node, force: bool = False) -> Path:
    """Write ``node`` as a template. An existing set of that name is replaced only with ``force``."""
    path = library_dir() / f"{name}.json"
    data = model.dumps(template(node)).encode()
    if force:
        write_files({path: data})
        return path
    tmp = _staged(path)
    try:
        tmp.write_bytes(data)
        os.link(tmp, path)  # exclusive and atomic: of two savers racing for a new name, one wins
    except FileExistsError:
        raise SystemExit(f"a saved set named {name!r} exists; pass --force to replace it") from None
    finally:
        tmp.unlink(missing_ok=True)
    return path


def load(name: str) -> model.Node:
    path = library_dir() / f"{name}.json"
    if not path.exists():
        raise SystemExit(f"no saved set named {name!r} in {library_dir()}")
    return template(model.loads(path.read_text()))  # sets saved before templates carry live ids


def signature() -> tuple:
    """Changes whenever a set is added, removed, renamed or rewritten."""
    out = []
    for p in library_dir().glob("*.json"):
        try:
            out.append((p.name, p.stat().st_mtime_ns))
        except FileNotFoundError:  # removed or renamed by another process mid-scan
            continue
    return tuple(sorted(out))


def names() -> list[tuple[str, str]]:
    """(name, kind) for every set; a file that does not load is listed as "unreadable"."""
    out = []
    for p in sorted(library_dir().glob("*.json")):
        try:
            kind = model.loads(p.read_text()).__class__.__name__.lower()
        except FileNotFoundError:  # removed or renamed by another process mid-scan
            continue
        except (OSError, ValueError, TypeError):  # half-written, hand-edited, or from a newer tabwright
            kind = "unreadable"
        out.append((p.stem, kind))
    return out


def rename(old: str, new: str) -> Path:
    src = library_dir() / f"{old}.json"
    dst = library_dir() / f"{new}.json"
    if not src.exists():
        raise SystemExit(f"no saved set named {old!r}")
    if dst.exists():
        raise SystemExit(f"{new!r} already exists")
    return src.rename(dst)


def delete(name: str) -> None:
    path = library_dir() / f"{name}.json"
    if not path.exists():
        raise SystemExit(f"no saved set named {name!r}")
    path.unlink()
