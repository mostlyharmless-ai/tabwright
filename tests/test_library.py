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
    # another process creates the file between our check and our write: we must not overwrite it
    real_open = type(lib).open

    def racing_open(self, mode="r", *a, **k):
        if mode == "x" and self.name == "race.json":
            self.write_text("theirs")
        return real_open(self, mode, *a, **k)

    monkeypatch.setattr(type(lib), "open", racing_open)
    with pytest.raises(SystemExit):
        library.save("race", _named())
    assert (lib / "race.json").read_text() == "theirs"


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


def test_gui_library_pane_follows_the_folder(lib, monkeypatch):
    pytest.importorskip("PySide6")
    import os

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QMessageBox

    from tabwright.gui import MainWindow

    QApplication.instance() or QApplication([])
    w = MainWindow()
    assert w.lib.count() == 0
    library.save("from-cli", _named().windows[0].items[1])  # written behind the GUI's back
    w.poll()
    assert [w.lib.item(i).text() for i in range(w.lib.count())] == ["from-cli  (group)"]
    w.lib.setCurrentRow(0)
    library.save("another", _named().windows[1])
    w.poll()
    assert w.lib_selected() == "from-cli" and w.lib.count() == 2  # selection kept across a refresh

    # a malformed file is listed as unreadable; the rest of the pane survives
    (lib / "broken.json").write_text("{not json")
    w.poll()
    assert w.lib.count() == 3 and "broken  (unreadable)" in [w.lib.item(i).text() for i in range(3)]

    # Save selected as… over an existing name asks; "No" leaves the set alone
    asked = []
    monkeypatch.setattr("PySide6.QtWidgets.QInputDialog.getText", lambda *a, **k: ("from-cli", True))
    monkeypatch.setattr(
        QMessageBox, "question", lambda *a: asked.append(a[2]) or QMessageBox.StandardButton.No
    )
    w.set_session(_named(), "test")
    w.lib_save()
    assert asked and "Replace it?" in asked[0] and library.load("from-cli").title == "work"
