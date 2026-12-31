"""Named sets: saved session/window/group/tabset documents in the XDG data dir."""

from __future__ import annotations

import contextlib
import fcntl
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
LIVE_KEYS = {
    "tabId",
    "groupId",
    "windowId",
    "focused",
    "seen",
    "live",
    "reconcile",
    "lastAccessed",
    "usage_key",
}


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


class Refused(Exception):
    """An edit that could not be applied as asked. Nothing was written."""


class Partial(Exception):
    """A multi-set edit failed after some sets were written; ``step`` records what was written,
    so it can be undone. Writes are ordered so that this can duplicate an item, never lose one."""

    def __init__(self, step, cause):
        super().__init__(str(cause))
        self.step = step


Step = list  # [(path, bytes before or None, bytes after or None)], in the order written
UNREADABLE = object()  # what edit passes for a set whose file does not load: deletable, not editable


@contextlib.contextmanager
def locked():
    """The one library-wide lock every writer takes (an advisory flock on .lock in the folder),
    from reading what it will change to writing it. Readers take none: each write is an atomic
    rename, so a reader sees a set's old bytes or its new ones, never a mixture."""
    d = library_dir()
    with (d / ".lock").open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            for tmp in d.glob(".*.tmp"):  # left by a writer that died mid-write; no one else is writing
                tmp.unlink(missing_ok=True)
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def _path(name: str) -> Path:
    return library_dir() / f"{name}.json"


def _read(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def _write(path: Path, data: bytes | None) -> None:
    """One file, never written over in place: the new bytes are staged in full beside it and then
    renamed over it (atomic), so a full disk leaves the old file whole. Caller holds the lock."""
    if data is None:
        path.unlink(missing_ok=True)
        return
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")  # not *.json: never listed as a set
    try:
        tmp.write_bytes(data)
    except OSError:
        tmp.unlink(missing_ok=True)
        raise
    os.replace(tmp, path)


def _encode(node: model.Node | None) -> bytes | None:
    return None if node is None else model.dumps(template(node)).encode()


def edit(names: list[str], change) -> Step:
    """Change sets under the lock: read ``names`` fresh (None for a set that does not exist), call
    ``change(sets)``, which returns ``[(name, node or None to delete), ...]`` in the order to write
    them (raise Refused to write nothing), and write each, one atomic file at a time. Returns the
    step for undo. Order a move destination-first: a failure part-way then leaves a duplicate."""
    with locked():
        sets = {}
        for n in names:
            data = _read(_path(n))
            try:
                sets[n] = None if data is None else template(model.loads(data.decode()))
            except (ValueError, TypeError):
                sets[n] = UNREADABLE
        step: Step = []
        for n, node in change(sets):
            before, after = _read(_path(n)), _encode(node)
            try:
                _write(_path(n), after)
            except OSError as e:
                if step:
                    raise Partial(step, e) from e
                raise
            step.append((_path(n), before, after))
        return step


def restore(step: Step) -> None:
    """Undo ``step`` under the lock, only if every file still has the bytes the step left; files
    are put back in reverse order, so a failure part-way duplicates rather than loses."""
    with locked():
        changed = [p.stem for p, _, after in step if _read(p) != after]
        if changed:
            raise Refused(f"{', '.join(changed)} changed outside since that edit")
        done = []
        for p, before, after in reversed(step):
            try:
                _write(p, before)
            except OSError as e:
                if not done:
                    raise
                # what is left to undo: the files not yet restored, as the step left them
                raise Partial([s for s in step if s[0] not in done], e) from e
            done.append(p)


def save(name: str, node: model.Node, force: bool = False) -> Path:
    """Write ``node`` as a template. An existing set of that name is replaced only with ``force``."""

    def change(sets):
        if sets[name] is not None and not force:
            raise SystemExit(f"a saved set named {name!r} exists; pass --force to replace it")
        return [(name, node)]

    edit([name], change)  # an unreadable file of that name counts as existing
    return _path(name)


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


def rename(old: str, new: str) -> Step:
    """Rename a set under the lock. Returns the step for undo."""
    src, dst = _path(old), _path(new)
    with locked():
        if not src.exists():
            raise SystemExit(f"no saved set named {old!r}")
        if dst.exists():
            raise SystemExit(f"{new!r} already exists")
        data = src.read_bytes()
        src.rename(dst)  # atomic
    return [(dst, None, data), (src, data, None)]


def delete(name: str) -> Step:
    """Delete a set under the lock. Returns the step for undo."""
    path = _path(name)
    with locked():
        data = _read(path)
        if data is None:
            raise SystemExit(f"no saved set named {name!r}")
        path.unlink()
    return [(path, data, None)]
