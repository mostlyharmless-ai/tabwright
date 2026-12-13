import os

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView, QApplication, QDialog, QInputDialog, QMessageBox

from tabwright import library, model
from tabwright.gui import MainWindow
from tabwright.gui_library import NODE, SET, NewSetDialog
from tests.test_cli import _named

ON = QAbstractItemView.DropIndicatorPosition.OnItem


@pytest.fixture
def win(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    QApplication.instance() or QApplication([])
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Yes)
    return MainWindow()


def rows(w):
    return {
        w.lib.topLevelItem(i).data(0, SET): w.lib.topLevelItem(i) for i in range(w.lib.topLevelItemCount())
    }


def find(w, set_name, text):
    return next(it for it in w.lib.items() if it.data(0, SET) == set_name and it.text(0) == text)


def disk(name):
    return model.loads((library.library_dir() / f"{name}.json").read_text())


def test_tree_shows_hierarchy_and_follows_the_folder(win):
    w = win
    assert w.lib.topLevelItemCount() == 0
    library.save("all", _named())  # written behind the GUI's back
    library.save("work", _named().windows[0].items[1])
    w.poll()
    r = rows(w)
    assert set(r) == {"all", "work"} and r["work"].text(1) == "(group)"
    assert [r["all"].child(i).text(0) for i in range(2)] == ["Window 0", "Window 1"]
    assert [r["work"].child(i).text(0) for i in range(2)] == ["repo", "CI"]
    r["all"].setExpanded(True)
    r["work"].setSelected(True)
    library.save("more", _named().windows[1])
    w.poll()
    r = rows(w)
    assert r["all"].isExpanded() and r["work"].isSelected() and len(r) == 3  # kept across a refresh
    (library.library_dir() / "broken.json").write_text("{not json")
    w.poll()
    assert rows(w)["broken"].text(1) == "(unreadable)" and len(rows(w)) == 4


def test_drag_within_moves_and_writes_both_sets_and_undo_restores(win):
    w = win
    library.save("work", _named().windows[0].items[1])  # group: repo, CI
    library.save("docs", _named().windows[1])  # window: [Docs group: B, x]
    w.lib.refresh(force=True)
    ci = find(w, "work", "CI")
    docs_group = find(w, "docs", "Docs")
    target, tset, index = w.lib.target_at(docs_group, ON)
    w.lib.move_within([(ci.data(0, NODE), "work")], target, tset, index)
    assert [t.url for t in disk("work").tabs] == ["https://git.example/org/repo"]
    assert [t.url for t in disk("docs").items[0].tabs][-1] == "https://ci.example/"
    # a group cannot go inside a group: refused, nothing written
    before = (library.library_dir() / "docs.json").read_text()
    w.lib.move_within(
        [(find(w, "docs", "Docs").data(0, NODE), "docs")], rows(w)["work"].data(0, NODE), "work", 0
    )
    assert (library.library_dir() / "docs.json").read_text() == before
    w.lib.undo()
    assert [t.url for t in disk("work").tabs] == ["https://git.example/org/repo", "https://ci.example/"]
    assert len(disk("docs").items[0].tabs) == 2


def test_drag_from_main_tree_makes_or_fills_a_set(win, monkeypatch):
    w = win
    s = _named()
    for t in s.tabs():
        t.extra["tabId"] = id(t)  # as if loaded through the bridge
    w.set_session(s, "test")
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("from-tree", True))
    w.lib.copy_in([s.windows[0].items[1]], None, None, 0)  # onto empty space: a new set
    g = disk("from-tree")
    assert g.title == "work" and all(not t.extra for t in g.tabs)  # a template copy
    w.lib.copy_in([s.windows[0].items[0]], rows(w)["from-tree"].data(0, NODE), "from-tree", 0)  # onto the set
    assert [t.title for t in disk("from-tree").tabs] == ["Inbox", "repo", "CI"]
    assert s.windows[0].items[0].title == "Inbox"  # the tree keeps its own tab: a copy went in
    w.lib.undo()
    assert [t.title for t in disk("from-tree").tabs] == ["repo", "CI"]
    w.lib.undo()
    assert not library.exists("from-tree")


def test_drag_into_main_tree_inserts_copies(win):
    w = win
    library.save("work", _named().windows[0].items[1])
    w.lib.refresh(force=True)
    w.set_session(_named(), "test")
    find(w, "work", "repo").setSelected(True)
    group = w.session.windows[1].items[0]
    w.insert_copies(w.lib.selected_copies(), group, 0)
    assert group.tabs[0].url == "https://git.example/org/repo"
    w.lib.clearSelection()
    rows(w)["work"].setSelected(True)
    w.insert_copies(w.lib.selected_copies(), None, 0)  # a group on empty space gets a window
    assert len(w.session.windows) == 3
    assert disk("work").title == "work"  # the library is untouched


def test_rename_in_place_delete_and_undo(win):
    w = win
    library.save("work", _named().windows[0].items[1])
    library.save("all", _named())
    w.lib.refresh(force=True)
    rows(w)["work"].setText(0, "renamed")
    assert library.exists("renamed") and not library.exists("work")
    rows(w)["renamed"].setText(0, "all")  # taken: refused
    assert library.exists("renamed")
    find(w, "all", "Docs").setText(0, "Documentation")
    assert disk("all").windows[1].items[0].title == "Documentation"
    w.lib.undo()
    assert disk("all").windows[1].items[0].title == "Docs"
    w.lib.undo()
    assert library.exists("work") and not library.exists("renamed")
    w.lib.clearSelection()
    find(w, "all", "Late").setSelected(True)
    rows(w)["work"].setSelected(True)
    w.lib.delete_selected()
    assert not library.exists("work") and "https://a.example/late" not in [t.url for t in disk("all").tabs()]
    w.lib.undo()
    assert library.exists("work") and "https://a.example/late" in [t.url for t in disk("all").tabs()]


def test_new_set_from_urls_dialog(win):
    d = NewSetDialog(win)
    d.name.setText("news")
    d.urls.setPlainText("https://a/\n\n  https://b/ ")
    d.color.setCurrentText("red")
    g = d.node()
    assert (g.title, g.color, [t.url for t in g.tabs]) == ("news", "red", ["https://a/", "https://b/"])
    d.kind.setCurrentText("window")
    assert isinstance(d.node(), model.Window) and not d.title.isEnabled()
    d.urls.setPlainText("")
    assert d.node() is None
    assert QDialog  # imported for the dialog type


def test_open_in_browser_and_deploy_window_send_copies(win, monkeypatch):
    w = win
    sent = []
    monkeypatch.setattr(
        "tabwright.live.open_windows",
        lambda ws, b, d: sent.append(ws) or {"windows": [1] * len(ws), "tabs": 0, "groups": 0},
    )
    library.save("work", _named().windows[0].items[1])
    library.save("all", _named())
    w.lib.refresh(force=True)
    w.lib.open_in_browser(rows(w)["work"].data(0, NODE))
    assert len(sent[-1]) == 1 and sent[-1][0].items[0].title == "work"  # a group opens as a window
    w.lib.open_in_browser(rows(w)["all"].data(0, NODE))
    assert len(sent[-1]) == 2  # a session opens its windows
    s = _named()
    s.windows[0].items[0].extra["tabId"] = 5
    w.set_session(s, "test")
    w.open_windows([library.template(s.windows[0])])  # what Deploy window sends
    assert sent[-1][0].items[0].extra == {}  # a copy, never a live tab id

    def old(*a):
        raise SystemExit("browser refused open: unknown op open")

    monkeypatch.setattr("tabwright.live.open_windows", old)
    shown = []
    monkeypatch.setattr(w, "status", shown.append)
    w.open_windows([model.Window()])
    assert "reload the extension" in shown[-1]


def test_save_selected_asks_before_replacing(win, monkeypatch):
    w = win
    library.save("taken", _named().windows[1])
    w.lib.refresh(force=True)
    w.set_session(_named(), "test")
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("taken", True))
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.StandardButton.No)
    w.lib_save()
    assert isinstance(disk("taken"), model.Window)  # not replaced


def test_a_group_selected_with_its_own_tab_acts_once(win):
    w = win
    library.save("all", _named())
    w.lib.refresh(force=True)
    find(w, "all", "Docs").setSelected(True)
    find(w, "all", "B").setSelected(True)  # a tab inside the selected group
    assert len(w.lib.selected_copies()) == 1  # the group, once; not the tab again
    w.lib.delete_selected()
    assert disk("all").windows[1].items == []  # the group went; no crash
    w.lib.undo()
    w.lib.clearSelection()
    find(w, "all", "Docs").setSelected(True)
    find(w, "all", "x").setSelected(True)
    moving = [(it.data(0, NODE), it.data(0, SET)) for it in w.lib.top_selected()]
    target, tset, index = w.lib.target_at(rows(w)["all"].child(0), ON)  # Window 0
    w.lib.move_within(moving, target, tset, index)
    moved = disk("all").windows[0].items[-1]
    assert isinstance(moved, model.Group) and moved.title == "Docs" and len(moved.tabs) == 2  # whole


def test_a_whole_set_drags_out_into_the_main_tree(win):
    w = win
    library.save("one-tab", _named().windows[0].items[0])  # a single-tab set
    w.lib.refresh(force=True)
    assert rows(w)["one-tab"].flags() & Qt.ItemFlag.ItemIsDragEnabled
    w.set_session(_named(), "test")
    rows(w)["one-tab"].setSelected(True)
    group = w.session.windows[0].items[1]
    w.insert_copies(w.lib.selected_copies(), group, 0)
    assert group.tabs[0].title == "Inbox"
    before = (library.library_dir() / "one-tab.json").read_text()
    moving = [(it.data(0, NODE), it.data(0, SET)) for it in w.lib.top_selected() if it.parent()]
    w.lib.move_within(moving, rows(w)["one-tab"].data(0, NODE), "one-tab", 0)  # a set row is not moved
    assert (library.library_dir() / "one-tab.json").read_text() == before


def test_undo_never_overwrites_a_change_made_outside_the_gui(win, monkeypatch):
    w = win
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("mine", True))
    w.set_session(_named(), "test")
    w.lib.copy_in([w.session.windows[1].items[0]], None, None, 0)  # the GUI creates "mine"
    library.save("mine", _named().windows[0], force=True)  # then the CLI rewrites it
    shown = []
    monkeypatch.setattr(w.lib, "status", shown.append)
    w.lib.undo()
    assert library.exists("mine") and isinstance(disk("mine"), model.Window)  # kept
    assert "changed outside the GUI" in shown[-1]


def test_identical_tabs_move_by_identity(win):
    w = win
    twin = model.Window(
        items=[model.Tab("https://same/"), model.Tab("https://same/"), model.Tab("https://other/")]
    )
    library.save("twins", twin)
    library.save("work", _named().windows[0].items[1])
    w.lib.refresh(force=True)
    row = rows(w)["twins"]
    second, first = row.child(1), row.child(0)
    moving = [(second.data(0, NODE), "twins"), (first.data(0, NODE), "twins")]  # selected in reverse
    target, tset, index = w.lib.target_at(rows(w)["work"], ON)
    w.lib.move_within(moving, target, tset, index)
    assert [t.url for t in disk("twins").items] == ["https://other/"]
    assert [t.url for t in disk("work").tabs][-2:] == ["https://same/", "https://same/"]


def test_main_tree_selection_of_a_group_and_its_tab_copies_once(win, monkeypatch):
    w = win
    w.set_session(_named(), "test")
    for it in w.iter_items():
        if it.data(0, NODE) is w.session.windows[1].items[0] or it.text(0) == "B":
            it.setSelected(True)
    assert len(w.selected_nodes()) == 2 and len(w.top_selected_nodes()) == 1
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("docs", True))
    w.lib.copy_in(w.top_selected_nodes(), None, None, 0)
    assert [t.title for t in disk("docs").tabs] == ["B", "x"]  # the group, its tab not doubled


def test_an_edit_never_overwrites_a_set_changed_outside_the_gui(win, monkeypatch):
    w = win
    library.save("work", _named().windows[0].items[1])
    library.save("docs", _named().windows[1])
    w.lib.refresh(force=True)
    ci = find(w, "work", "CI")
    target, tset, index = w.lib.target_at(rows(w)["docs"], ON)
    g = _named().windows[0].items[1]
    g.tabs.append(model.Tab("https://added-by-cli/"))
    library.save("work", g, force=True)  # the CLI adds a tab; the GUI has not re-read yet
    shown = []
    monkeypatch.setattr(w.lib, "status", shown.append)
    w.lib.move_within([(ci.data(0, NODE), "work")], target, tset, index)
    assert "https://added-by-cli/" in [t.url for t in disk("work").tabs]  # kept
    assert "changed outside the GUI" in shown[-1]
    assert len(disk("docs").items[0].tabs) == 2  # the other set of the move was not written either
    # after the re-read, the same edit goes through
    ci = find(w, "work", "CI")
    target, tset, index = w.lib.target_at(rows(w)["docs"], ON)
    w.lib.move_within([(ci.data(0, NODE), "work")], target, tset, index)
    assert [t.url for t in disk("work").tabs] == ["https://git.example/org/repo", "https://added-by-cli/"]


def test_a_dialog_holds_the_pane_and_a_change_meanwhile_is_caught(win, monkeypatch):
    w = win
    library.save("docs", _named().windows[1])
    w.lib.refresh(force=True)
    item = find(w, "docs", "Docs")

    def dialog(*a, **k):  # while the Colour dialog is open, the CLI rewrites the set and the GUI polls
        library.save("docs", _named().windows[0], force=True)
        w.poll()
        return "red", True

    monkeypatch.setattr(QInputDialog, "getItem", dialog)
    w.lib.recolour(item)  # no "already deleted" error: the pane did not re-read during the dialog
    assert isinstance(disk("docs").items[0], model.Tab)  # the outside change stands; not overwritten


def test_an_unreadable_set_is_deletable_and_undo_restores_its_bytes(win):
    w = win
    raw = b"\xff\xfe not utf-8"
    (library.library_dir() / "junk.json").write_bytes(raw)
    w.lib.refresh(force=True)
    assert rows(w)["junk"].text(1) == "(unreadable)"
    rows(w)["junk"].setSelected(True)
    w.lib.delete_selected()
    assert not library.exists("junk")
    w.lib.undo()
    assert (library.library_dir() / "junk.json").read_bytes() == raw


def test_a_multi_selection_keeps_tree_order_whatever_the_click_order(win, monkeypatch):
    w = win
    library.save("work", _named().windows[0].items[1])  # repo, CI
    library.save("docs", _named().windows[1])
    w.lib.refresh(force=True)
    w.lib.clearSelection()
    find(w, "work", "CI").setSelected(True)  # clicked first
    find(w, "work", "repo").setSelected(True)
    assert [it.text(0) for it in w.lib.top_selected()] == ["repo", "CI"]
    moving = [(it.data(0, NODE), it.data(0, SET)) for it in w.lib.top_selected()]
    target, tset, index = w.lib.target_at(rows(w)["docs"].child(0), ON)
    w.lib.move_within(moving, target, tset, index)
    assert [t.title for t in disk("docs").items[0].tabs][-2:] == ["repo", "CI"]
    w.set_session(_named(), "test")
    for it in w.iter_items():
        if it.text(0) in ("CI", "repo"):
            it.setSelected(True)
    assert [n.title for n in w.top_selected_nodes()] == ["repo", "CI"]


def test_the_context_menu_holds_the_pane(win, monkeypatch):
    w = win
    library.save("docs", _named().windows[1])
    w.lib.refresh(force=True)
    held = []
    monkeypatch.setattr(w.lib, "show_menu", lambda m, pos: held.append(w.lib.busy))
    w.lib.menu(w.lib.visualItemRect(rows(w)["docs"]).center())
    assert held == [1]  # a poll while the menu is open does not re-read


def test_a_set_without_read_permission_is_listed_and_not_fatal(win, monkeypatch):
    w = win
    library.save("fine", _named().windows[1])
    locked = library.library_dir() / "locked.json"
    locked.write_text("{}")
    real = type(locked).read_bytes

    def denied(self):
        if self.name == "locked.json":
            raise PermissionError(13, "Permission denied", str(self))
        return real(self)

    monkeypatch.setattr(type(locked), "read_bytes", denied)
    w.lib.refresh(force=True)
    assert rows(w)["locked"].text(1) == "(unreadable)" and rows(w)["fine"].text(1) == "(window)"
    shown = []
    monkeypatch.setattr(w.lib, "status", shown.append)
    rows(w)["locked"].setSelected(True)
    w.lib.delete_selected()  # cannot be snapshotted for undo: refused with a reason, no crash
    assert locked.exists() and "locked.json" in shown[-1] and "not changed" in shown[-1]


def test_a_session_set_dropped_between_windows_lands_there(win):
    w = win
    library.save("all", _named())  # two windows
    w.lib.refresh(force=True)
    s = _named()
    w.set_session(s, "test")
    first = s.windows[0]
    rows(w)["all"].setSelected(True)
    w.insert_copies(w.lib.selected_copies(), None, 0)  # dropped before Window 0
    assert len(w.session.windows) == 4 and w.session.windows[2] is first


def test_a_move_that_fails_halfway_is_put_back(win, monkeypatch):
    w = win
    library.save("work", _named().windows[0].items[1])
    library.save("docs", _named().windows[1])
    w.lib.refresh(force=True)
    d = library.library_dir()
    before = {n: (d / f"{n}.json").read_bytes() for n in ("work", "docs")}
    real, calls = type(d).write_bytes, []

    def disk_full(self, data):  # the second staged file is cut short, as on a full disk
        calls.append(self.name)
        if len(calls) == 2:
            real(self, data[:50])
            raise OSError(28, "No space left on device", str(self))
        return real(self, data)

    monkeypatch.setattr(type(d), "write_bytes", disk_full)
    shown = []
    monkeypatch.setattr(w.lib, "status", shown.append)
    ci = find(w, "work", "CI")
    target, tset, index = w.lib.target_at(rows(w)["docs"], ON)
    w.lib.move_within([(ci.data(0, NODE), "work")], target, tset, index)
    monkeypatch.setattr(type(d), "write_bytes", real)
    assert len(calls) == 2 and "not changed" in shown[-1]
    assert {n: (d / f"{n}.json").read_bytes() for n in ("work", "docs")} == before  # byte-identical
    assert sorted(p.name for p in d.iterdir()) == ["docs.json", "work.json"]  # no staged file left
    assert not w.lib.undo_stack


def test_an_undo_that_fails_halfway_is_put_back_and_kept(win, monkeypatch):
    w = win
    library.save("work", _named().windows[0].items[1])
    library.save("docs", _named().windows[1])
    w.lib.refresh(force=True)
    ci = find(w, "work", "CI")
    target, tset, index = w.lib.target_at(rows(w)["docs"], ON)
    w.lib.move_within([(ci.data(0, NODE), "work")], target, tset, index)
    after = {n: (library.library_dir() / f"{n}.json").read_bytes() for n in ("work", "docs")}
    real, calls = type(library.library_dir()).write_bytes, []

    def flaky(self, data):
        calls.append(self.name)
        if len(calls) == 2:
            raise PermissionError(13, "Permission denied", str(self))
        return real(self, data)

    monkeypatch.setattr(type(library.library_dir()), "write_bytes", flaky)
    shown = []
    monkeypatch.setattr(w.lib, "status", shown.append)
    w.lib.undo()
    assert "not undone" in shown[-1]
    monkeypatch.setattr(type(library.library_dir()), "write_bytes", real)
    assert {n: (library.library_dir() / f"{n}.json").read_bytes() for n in ("work", "docs")} == after
    assert len(w.lib.undo_stack) == 1  # kept: it can be tried again
    w.lib.undo()
    assert [t.title for t in disk("work").tabs] == ["repo", "CI"]


def test_a_set_with_a_malformed_extra_is_listed_unreadable(win):
    w = win
    library.save("fine", _named().windows[1])
    (library.library_dir() / "odd.json").write_text(
        '{"kind": "tab", "url": "https://example.com", "extra": null}'
    )
    w.lib.refresh(force=True)  # also what MainWindow does at start-up
    assert rows(w)["odd"].text(1) == "(unreadable)" and rows(w)["fine"].text(1) == "(window)"


def test_a_set_with_a_wrongly_typed_field_is_listed_unreadable(win):
    w = win
    library.save("fine", _named().windows[1])
    bad = '{"kind": "window", "items": [{"kind": "tab", "url": "https://e/", "title": 42}]}'
    (library.library_dir() / "numeric-title.json").write_text(bad)
    w.lib.refresh(force=True)
    assert rows(w)["numeric-title"].text(1) == "(unreadable)" and rows(w)["fine"].text(1) == "(window)"


def test_a_set_whose_kind_is_not_text_is_listed_unreadable(win):
    w = win
    (library.library_dir() / "odd-kind.json").write_text('{"kind": []}')
    w.lib.refresh(force=True)
    assert rows(w)["odd-kind"].text(1) == "(unreadable)"
    assert ("odd-kind", "unreadable") in library.names()


def test_corrupted_sets_never_break_the_listing_or_the_pane(win):
    import copy
    import json
    import random

    rnd = random.Random(7)
    base = json.loads(model.dumps(_named()))
    junk = [[], {}, None, 42, 3.5, "x", True, [1], {"a": 1}, ""]

    def paths(d, p=()):
        yield p
        kids = d.items() if isinstance(d, dict) else enumerate(d) if isinstance(d, list) else ()
        for k, v in kids:
            yield from paths(v, (*p, k))

    every = [p for p in paths(base) if p]
    for _ in range(300):
        doc = copy.deepcopy(base)
        for p in rnd.sample(every, rnd.randint(1, 3)):
            cur = doc
            try:
                for k in p[:-1]:
                    cur = cur[k]
                cur[p[-1]] = copy.deepcopy(rnd.choice(junk))
            except (KeyError, IndexError, TypeError):
                pass
        (library.library_dir() / "f.json").write_text(json.dumps(doc))
        assert library.names()[0][0] == "f"  # listed, readable or not, without raising
        win.lib.refresh(force=True)  # drawn, readable or not, without raising


def test_renaming_an_unreadable_set_fails_cleanly(win, monkeypatch):
    w = win
    locked = library.library_dir() / "locked.json"
    locked.write_text("{}")
    real = type(locked).read_bytes

    def denied(self):
        if self.name == "locked.json":
            raise PermissionError(13, "Permission denied", str(self))
        return real(self)

    monkeypatch.setattr(type(locked), "read_bytes", denied)
    w.lib.refresh(force=True)
    shown = []
    monkeypatch.setattr(w.lib, "status", shown.append)
    rows(w)["locked"].setText(0, "renamed")
    assert locked.exists() and not library.exists("renamed")
    assert "not renamed" in shown[-1] and "renamed" not in rows(w)  # the pane shows the real name
