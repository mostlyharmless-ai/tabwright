import json

import pytest

from tabwright import cli, library, model
from tests.test_cli import _named


@pytest.fixture(autouse=True)
def lib(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    return library.library_dir()


def _live_ids(s: model.Session) -> model.Session:
    """Tag a session the way a live snapshot does."""
    s.extra.update(seen=[1, 2], live=True, reconcile={"kept": 1})
    for wi, w in enumerate(s.windows):
        w.extra.update(windowId=wi, focused=True)
        for it in w.items:
            it.extra["tabId" if isinstance(it, model.Tab) else "groupId"] = id(it)
            for t in getattr(it, "tabs", []):
                t.extra.update(tabId=id(t), session_id=7)  # session_id: a session-file id, kept
    return s


def _extras(d):
    out = [d.get("extra", {})]
    for k in ("windows", "items", "tabs"):
        for c in d.get(k, []):
            out += _extras(c)
    return out


def test_sets_are_templates_on_save_and_load(lib):
    library.save("all", _live_ids(_named()))
    on_disk = json.loads((lib / "all.json").read_text())
    keys = {k for e in _extras(on_disk) for k in e}
    assert keys == {"session_id"}  # every live key gone, the file's own ids kept
    # a set written before templates: live ids on disk are stripped on load
    (lib / "old.json").write_text(model.dumps(_live_ids(_named())))
    loaded = model.to_dict(library.load("old"))
    assert {k for e in _extras(loaded) for k in e} == {"session_id"}
    assert [t.url for t in library.load("old").tabs()] == [t.url for t in _named().tabs()]


def test_save_is_exclusive_for_a_new_name(lib, monkeypatch):
    # another process creates the file between our staging and our link: we must not overwrite it
    import os
    import pathlib

    real_link = os.link

    def racing_link(src, dst):
        pathlib.Path(dst).write_text("theirs")
        return real_link(src, dst)

    monkeypatch.setattr("tabwright.library.os.link", racing_link)
    with pytest.raises(SystemExit):
        library.save("race", _named())
    assert (lib / "race.json").read_text() == "theirs"
    assert [p.name for p in lib.iterdir()] == ["race.json"]  # the staged file is gone


def test_a_save_cut_short_leaves_the_old_set_whole(lib, monkeypatch):
    library.save("big", _named())
    before = (lib / "big.json").read_bytes()
    real = type(lib).write_bytes

    def disk_full(self, data):
        real(self, data[:40])
        raise OSError(28, "No space left on device", str(self))

    monkeypatch.setattr(type(lib), "write_bytes", disk_full)
    with pytest.raises(OSError):
        library.save("big", _named().windows[1], force=True)
    assert (lib / "big.json").read_bytes() == before and [p.name for p in lib.iterdir()] == ["big.json"]


def test_a_set_vanishing_mid_scan_is_skipped(lib, monkeypatch):
    library.save("stays", _named())
    library.save("goes", _named())
    real_stat, real_read = type(lib).stat, type(lib).read_text

    def gone(real):
        def f(self, *a, **k):
            if self.name == "goes.json":
                raise FileNotFoundError(self)
            return real(self, *a, **k)

        return f

    monkeypatch.setattr(type(lib), "stat", gone(real_stat))
    monkeypatch.setattr(type(lib), "read_text", gone(real_read))
    assert [n for n, _ in library.signature()] == ["stays.json"]
    assert library.names() == [("stays", "session")]


def test_save_refuses_to_replace_without_force(tmp_path, capsys):
    f = tmp_path / "s.json"
    f.write_text(model.dumps(_named()))
    cli.main(["save", "-f", str(f), "work", "group:work"])
    with pytest.raises(SystemExit) as e:
        cli.main(["save", "-f", str(f), "work", "w1/group:docs"])
    assert "exists; pass --force" in str(e.value)
    assert library.load("work").title == "work"
    cli.main(["save", "-f", str(f), "work", "w1/group:docs", "--force"])
    assert library.load("work").title == "Docs"
