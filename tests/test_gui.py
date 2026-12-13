import os

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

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
