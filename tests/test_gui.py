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
