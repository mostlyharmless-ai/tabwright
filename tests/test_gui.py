import os

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from tabwright import model
from tabwright.gui import NODE, MainWindow, move_node
from tests.test_snss import sample


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_tree_mirrors_model_and_rebuild(app):
    w = MainWindow()
    w.set_session(sample(), "test")
    root = w.tree.invisibleRootItem()
    assert root.childCount() == 2
    w0 = root.child(0)
    assert [type(w0.child(i).data(0, NODE)).__name__ for i in range(w0.childCount())] == [
        "Tab",
        "Group",
        "Tab",
    ]
    assert w0.child(1).childCount() == 2


def test_move_node_rules():
    s = sample()
    tab = s.windows[1].items[0]
    group = s.windows[0].items[1]
    assert move_node(s, tab, group, 0) and group.tabs[0] is tab and not s.windows[1].items
    assert not move_node(s, group, group, 0)  # group into group refused
    assert move_node(s, group, s.windows[1], 0) and s.windows[1].items[0] is group
    assert move_node(s, s.windows[1], None, 0) and s.windows[0].items[0] is group


def test_group_ungroup_drop(app):
    w = MainWindow()
    w.set_session(sample(), "test")
    g = w.session.windows[0].items[1]
    w.ungroup([g])
    assert len(w.session.windows[0].groups()) == 0 and len(w.session.windows[0].tabs()) == 4
    w.drop([w.session.windows[1]])
    assert len(w.session.windows) == 1
    assert w.tree.invisibleRootItem().childCount() == 1


def test_apply_bridge_asks_again_only_for_the_close_guard(app, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from tabwright import gui

    w = MainWindow()
    w.set_session(sample(), "test")
    asked, calls = [], []
    monkeypatch.setattr(
        QMessageBox, "question", lambda *a: asked.append(a[2]) or QMessageBox.StandardButton.Yes
    )

    def refuse_then_apply(session, b, data_dir, replace=False):
        calls.append(replace)
        if not replace:  # the companion's wording, as live.request relays it
            raise SystemExit("browser refused apply: refused: applying would close 1 open tab(s)")
        return session

    monkeypatch.setattr(gui.live, "apply", refuse_then_apply)
    w.apply_bridge()
    assert calls == [False, True] and len(asked) == 2 and "anyway" in asked[1]

    def down(*a, **k):
        raise SystemExit("no live bridge at /x")

    asked.clear()
    monkeypatch.setattr(gui.live, "apply", down)
    w.apply_bridge()
    assert len(asked) == 1  # the usual confirmation, and no offer to override a bridge failure


def test_main_tree_acts_on_the_named_twin(app, monkeypatch):
    from tests.test_cli import _twins

    w = MainWindow()
    s = _twins()
    w.set_session(s, "test")
    grouped = s.windows[0].items[1].tabs[0]
    assert w.path_of(grouped) == "w0/g1/t0" and w.path_of(s.windows[0].items[3]) == "w0/t3"
    assert move_node(s, grouped, s.windows[1], 1)  # dragged to the other window
    assert s.windows[0].items[1].tabs == [] and len(s.windows[0].tabs()) == 3

    s = _twins()
    w.set_session(s, "test")
    w.drop([s.windows[0].items[1].tabs[0]])
    assert s.windows[0].items[1].tabs == [] and len(s.windows[0].tabs()) == 3

    s = _twins()
    s.windows[0].items.append(model.Group("G", tabs=[model.Tab("https://x/", "X")]))  # an equal group
    w.set_session(s, "test")
    second = s.windows[0].items[4]
    w.ungroup([second])
    assert isinstance(s.windows[0].items[1], model.Group)  # the first, equal group is untouched

    s = _twins()
    w.set_session(s, "test")
    monkeypatch.setattr("tabwright.gui.QInputDialog.getText", lambda *a, **k: ("new", True))
    w.group_tabs([s.windows[0].items[1].tabs[0]])  # the grouped X
    assert s.windows[0].items[1].tabs == [] and [
        t.url for t in s.windows[0].items if isinstance(t, model.Tab)
    ] == ["https://x/", "https://y/", "https://x/"]


def test_report_tools_open_a_dialog_and_transforms_only_note(app, monkeypatch):
    from PySide6.QtWidgets import QDialog, QPlainTextEdit

    from tabwright import tools

    w = MainWindow()
    w.set_session(sample(), "test")
    shown = []
    monkeypatch.setattr(w, "status", shown.append)
    w.run_tool(tools.REGISTRY["stats"], [w.session])
    (dlg,) = w.findChildren(QDialog)
    assert (
        dlg.windowTitle() == "stats" and '"scope": "session"' in dlg.findChild(QPlainTextEdit).toPlainText()
    )
    w.run_tool(tools.REGISTRY["dedupe"], [w.session])
    assert len(w.findChildren(QDialog)) == 1 and shown[-1].startswith("dedupe: ")
    monkeypatch.setattr("tabwright.gui.QInputDialog.getText", lambda *a, text="", **k: (text, True))
    w.run_tool(tools.REGISTRY["cull"], [w.session])  # options at their defaults
    assert shown[-1].startswith("cull: ") and '"count": 0' in shown[-1]
    # an optional choice offers a blank first, so a group's plain usage report still runs
    offered = []
    monkeypatch.setattr(
        "tabwright.gui.QInputDialog.getItem",
        lambda _w, _t, _n, items, *a: (offered.append(items), (items[0], True))[1],
    )
    group = w.session.windows[0].items[0]
    w.run_tool(tools.REGISTRY["usage"], [group])
    assert offered[-1][0] == "" and "usage" in [d.windowTitle() for d in w.findChildren(QDialog)]
    # a choice the scope cannot take is refused in the status line, and the GUI stays up
    monkeypatch.setattr("tabwright.gui.QInputDialog.getItem", lambda _w, _t, _n, items, *a: ("site", True))
    w.run_tool(tools.REGISTRY["usage"], [group])
    assert shown[-1].startswith("usage: ") and "whole log" in shown[-1]


def _ask(w, msg, path):
    """Send one port request from a thread while this thread runs Qt's events, as the GUI would."""
    import threading
    import time

    from tabwright import gui_port

    out = {}

    def go():
        try:
            out["reply"] = gui_port.request(msg, path, timeout=5)
        except SystemExit as e:
            out["error"] = str(e)

    t = threading.Thread(target=go)
    t.start()
    deadline = time.time() + 10
    while t.is_alive() and time.time() < deadline:
        QApplication.processEvents()
        t.join(0.01)
    assert not t.is_alive(), "port request hung"
    return out


def test_agent_port_get_stage_and_undo(app, tmp_path):
    path = tmp_path / "gui.sock"
    w = MainWindow()
    before = sample()
    before.windows[0].items[0].extra["tabId"] = 7
    w.set_session(before, "test")
    assert w.start_port(path)

    got = _ask(w, {"op": "get"}, path)["reply"]
    assert got["staged"] == 0
    s = model.from_dict(got["session"])
    assert s.windows[0].items[0].extra["tabId"] == 7  # ids survive, so an edit can be applied live

    s.windows.pop()  # the proposal: drop the second window
    r = _ask(w, {"op": "stage", "session": model.to_dict(s), "note": "triage"}, path)["reply"]
    assert r == {"ok": True, "windows": 1, "tabs": len(s.tabs())}
    assert len(w.session.windows) == 1 and w.undo_stage_btn.isEnabled()
    assert _ask(w, {"op": "get"}, path)["reply"]["staged"] == 1

    w.undo_stage()
    assert w.session is before and not w.undo_stage_btn.isEnabled()

    assert "unknown op" in _ask(w, {"op": "apply"}, path)["error"]
    assert (
        "needs a session" in _ask(w, {"op": "stage", "session": model.to_dict(s.windows[0])}, path)["error"]
    )
    assert w.session is before  # refused stages change nothing

    bad = model.to_dict(s)
    bad["windows"][0]["geometry"] = {"width": 100}  # parses, then fails to render
    assert _ask(w, {"op": "stage", "session": bad}, path)["error"]
    assert w.session is before and not w.staged_before and not w.undo_stage_btn.isEnabled()
    assert w.tree.invisibleRootItem().childCount() == len(before.windows)  # the view is back too
    w.port.close()


def test_agent_port_refuses_to_stage_under_a_dialog_menu_or_drag(app, monkeypatch):
    from tabwright import gui

    w = MainWindow()
    before = sample()
    w.set_session(before, "test")
    stage = {"op": "stage", "session": model.to_dict(sample())}
    for name in ("activeModalWidget", "activePopupWidget"):  # a dialog, then a context menu
        with monkeypatch.context() as m:
            m.setattr(gui.QApplication, name, staticmethod(lambda: w))
            with pytest.raises(ValueError, match="busy with a dialog, menu or drag"):
                w.port_handle(stage)
    w.tree.dragging = True
    with pytest.raises(ValueError, match="busy"):
        w.port_handle(stage)
    w.tree.dragging = False
    assert w.session is before and not w.staged_before
    w.port_handle(stage)  # and once all is answered, it stages
    assert w.session is not before and w.staged_before == [before]


def test_agent_port_leaves_a_running_gui_alone(app, tmp_path):
    path = tmp_path / "gui.sock"
    first, second = MainWindow(), MainWindow()
    assert first.start_port(path)
    assert first.port_label.text() == "⇄ agent port"
    assert not second.start_port(path) and second.port is None
    assert (
        second.port_label.text() == "agent port off"
        and "another tabwright gui" in second.port_label.toolTip()
    )
    assert _ask(first, {"op": "get"}, path)["reply"]["ok"]  # the first still answers
    first.port.close()
    path.touch()  # a stale file from a GUI that died is replaced
    assert second.start_port(path)
    second.port.close()


def test_gui_get_without_a_gui_says_so(tmp_path, monkeypatch, capsys):
    from tabwright import cli

    monkeypatch.setenv("TABWRIGHT_GUI_SOCKET", str(tmp_path / "none.sock"))
    with pytest.raises(SystemExit, match="no tabwright gui is listening"):
        cli.main(["gui", "get"])
    with pytest.raises(SystemExit, match="needs a session file"):
        cli.main(["gui", "stage"])
    with pytest.raises(SystemExit, match="cannot read"):
        cli.main(["gui", "stage", str(tmp_path / "missing.json")])


def test_a_broken_qtnetwork_costs_the_port_not_the_gui(app, tmp_path, monkeypatch):
    import sys

    monkeypatch.setitem(sys.modules, "PySide6.QtNetwork", None)  # import now raises ImportError
    w = MainWindow()
    assert not w.start_port(tmp_path / "gui.sock") and w.port is None
    assert "QtNetwork failed to load" in w.statusBar().currentMessage()
    assert w.port_label.text() == "agent port off" and "QtNetwork" in w.port_label.toolTip()


def test_last_used_column(app, tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))  # an empty usage log
    now = 1_767_225_600_000
    monkeypatch.setattr("time.time", lambda: now / 1000)
    w = MainWindow()
    s = model.Session(
        browser="brave",
        windows=[
            model.Window(
                items=[
                    model.Tab(
                        url="https://a.example", title="A", extra={"lastAccessed": now - 3 * 86400_000}
                    ),
                    model.Tab(url="https://b.example", title="B"),
                ]
            )
        ],
    )
    w.set_session(s, "test")
    win = w.tree.topLevelItem(0)
    a, b = win.child(0), win.child(1)
    assert (a.text(1), a.text(2)) == ("3d ago", "https://a.example")
    assert "score 0.86" in a.toolTip(1)
    assert b.text(1) == "never"
