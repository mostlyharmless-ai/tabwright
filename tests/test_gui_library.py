import copy
import json
import os
import random
import threading

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView, QApplication, QInputDialog, QMessageBox

from tabwright import library, model
from tabwright.gui import NODE as MAIN_NODE
from tabwright.gui import MainWindow
from tabwright.gui_library import SET, LibraryTree, NewSetDialog
from tests.test_cli import _named

ON = QAbstractItemView.DropIndicatorPosition.OnItem


@pytest.fixture
def win(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    QApplication.instance() or QApplication([])
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Yes)
    monkeypatch.setattr(LibraryTree, "ask_clash", lambda *a: "replace")
    return MainWindow()


def rows(w):
    return {
        w.lib.topLevelItem(i).data(0, SET): w.lib.topLevelItem(i) for i in range(w.lib.topLevelItemCount())
    }


def find(w, set_name, text):
    return next(it for it in w.lib.items() if it.data(0, SET) == set_name and it.text(0) == text)


def addr(w, set_name, text):
    return w.lib.key(find(w, set_name, text))


def disk(name):
    return model.loads((library.library_dir() / f"{name}.json").read_text())


def raw(name):
    return (library.library_dir() / f"{name}.json").read_bytes()


def two_sets(w):
    library.save("work", _named().windows[0].items[1])  # group: repo, CI
    library.save("docs", _named().windows[1])  # window: [Docs group: B, x]
    w.lib.refresh(force=True)


def move(w, sources, target_item):
    target, index = w.lib.target_at(target_item, ON)
    w.lib.move_within(sources, target, index)


# ------------------------------------------------------------ viewing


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


@pytest.mark.parametrize(
    "text",
    [
        "{not json",
        '{"kind": "tab", "url": "https://e/", "extra": null}',
        '{"kind": "window", "items": [{"kind": "tab", "url": "https://e/", "title": 42}]}',
        '{"kind": []}',
    ],
)
def test_malformed_sets_are_listed_unreadable(win, text):
    library.save("fine", _named().windows[1])
    (library.library_dir() / "bad.json").write_text(text)
    win.lib.refresh(force=True)  # also what MainWindow does at start-up
    assert rows(win)["bad"].text(1) == "(unreadable)" and rows(win)["fine"].text(1) == "(window)"


def test_corrupted_sets_never_break_the_listing_or_the_pane(win):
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
    rows(w)["locked"].setText(0, "renamed")  # cannot be read, so cannot be kept for undo
    assert locked.exists() and not library.exists("renamed") and "not renamed" in shown[-1]


# ------------------------------------------------------------ moving within


def test_drag_within_moves_writes_both_sets_and_undo_restores(win):
    w = win
    two_sets(w)
    move(w, [addr(w, "work", "CI")], find(w, "docs", "Docs"))
    assert [t.url for t in disk("work").tabs] == ["https://git.example/org/repo"]
    assert [t.url for t in disk("docs").items[0].tabs][-1] == "https://ci.example/"
    before = raw("docs")
    move(w, [addr(w, "docs", "Docs")], rows(w)["work"])  # a group cannot go inside a group
    assert raw("docs") == before
    w.lib.undo()
    assert [t.url for t in disk("work").tabs] == ["https://git.example/org/repo", "https://ci.example/"]
    assert len(disk("docs").items[0].tabs) == 2


def test_an_edit_merges_with_an_outside_change_elsewhere_in_the_set(win):
    w = win
    two_sets(w)
    g = _named().windows[0].items[1]
    g.tabs.append(model.Tab("https://added-by-cli/"))
    library.save("work", g, force=True)  # the CLI adds a tab; the pane has not re-read
    move(w, [addr(w, "work", "CI")], find(w, "docs", "Docs"))  # the pane's addresses still hold
    assert [t.url for t in disk("work").tabs] == ["https://git.example/org/repo", "https://added-by-cli/"]
    assert disk("docs").items[0].tabs[-1].url == "https://ci.example/"


def test_an_address_that_now_points_elsewhere_is_refused(win, monkeypatch):
    w = win
    two_sets(w)
    g = _named().windows[0].items[1]
    g.tabs.reverse()  # the CLI reorders: index 1 is now repo, not CI
    library.save("work", g, force=True)
    shown = []
    monkeypatch.setattr(w.lib, "status", shown.append)
    before = {n: raw(n) for n in ("work", "docs")}
    move(w, [addr(w, "work", "CI")], find(w, "docs", "Docs"))
    assert {n: raw(n) for n in ("work", "docs")} == before and "changed since it was shown" in shown[-1]


def test_identical_tabs_move_by_identity(win):
    w = win
    twin = model.Window(
        items=[model.Tab("https://same/"), model.Tab("https://same/"), model.Tab("https://other/")]
    )
    library.save("twins", twin)
    library.save("work", _named().windows[0].items[1])
    w.lib.refresh(force=True)
    row = rows(w)["twins"]
    move(w, [w.lib.key(row.child(1)), w.lib.key(row.child(0))], rows(w)["work"])
    assert [t.url for t in disk("twins").items] == ["https://other/"]
    assert [t.url for t in disk("work").tabs][-2:] == ["https://same/", "https://same/"]


def test_a_multi_selection_keeps_tree_order_whatever_the_click_order(win):
    w = win
    two_sets(w)
    w.lib.clearSelection()
    find(w, "work", "CI").setSelected(True)  # clicked first
    find(w, "work", "repo").setSelected(True)
    assert [it.text(0) for it in w.lib.top_selected()] == ["repo", "CI"]
    move(w, [w.lib.key(it) for it in w.lib.top_selected()], rows(w)["docs"].child(0))
    assert [t.title for t in disk("docs").items[0].tabs][-2:] == ["repo", "CI"]


def test_a_group_selected_with_its_own_tab_acts_once(win):
    w = win
    library.save("all", _named())
    w.lib.refresh(force=True)
    find(w, "all", "Docs").setSelected(True)
    find(w, "all", "B").setSelected(True)
    assert len(w.lib.selected_copies()) == 1
    w.lib.delete_selected()
    assert disk("all").windows[1].items == []
    w.lib.undo()
    w.lib.clearSelection()
    find(w, "all", "Docs").setSelected(True)
    find(w, "all", "x").setSelected(True)
    move(w, [w.lib.key(it) for it in w.lib.top_selected()], rows(w)["all"].child(0))
    moved = disk("all").windows[0].items[-1]
    assert isinstance(moved, model.Group) and moved.title == "Docs" and len(moved.tabs) == 2


def test_a_move_whose_second_write_fails_leaves_a_duplicate_not_a_loss(win, monkeypatch):
    w = win
    two_sets(w)
    d = library.library_dir()
    real, calls = type(d).write_bytes, []

    def second_fails(self, data):  # the source write, after the destination
        calls.append(self.name)
        if len(calls) == 2:
            raise OSError(28, "No space left on device", str(self))
        return real(self, data)

    monkeypatch.setattr(type(d), "write_bytes", second_fails)
    shown = []
    monkeypatch.setattr(w.lib, "status", shown.append)
    move(w, [addr(w, "work", "CI")], find(w, "docs", "Docs"))
    monkeypatch.setattr(type(d), "write_bytes", real)
    assert calls[0].startswith(".docs.json")  # the destination was written first
    assert "https://ci.example/" in [t.url for t in disk("work").tabs]  # still in the source
    assert disk("docs").items[0].tabs[-1].url == "https://ci.example/"  # and in the destination
    assert "two sets" in shown[-1] and not list(d.glob(".*.tmp"))  # no staged file left behind
    w.lib.undo()  # the partial step was recorded
    assert len(disk("docs").items[0].tabs) == 2


# ------------------------------------------------------------ copying in and out


def test_drag_from_main_tree_makes_or_fills_a_set(win, monkeypatch):
    w = win
    s = _named()
    for t in s.tabs():
        t.extra["tabId"] = id(t)  # as if loaded through the bridge
    w.set_session(s, "test")
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("from-tree", True))
    w.lib.copy_in([s.windows[0].items[1]], None, 0)  # onto empty space: a new set
    g = disk("from-tree")
    assert g.title == "work" and all(not t.extra for t in g.tabs)  # a template copy
    target, _ = w.lib.target_at(rows(w)["from-tree"], ON)
    w.lib.copy_in([s.windows[0].items[0]], target, 0)
    assert [t.title for t in disk("from-tree").tabs] == ["Inbox", "repo", "CI"]
    w.lib.undo()
    assert [t.title for t in disk("from-tree").tabs] == ["repo", "CI"]
    w.lib.undo()
    assert not library.exists("from-tree")


def test_main_tree_selection_of_a_group_and_its_tab_copies_once(win, monkeypatch):
    w = win
    w.set_session(_named(), "test")
    for it in w.iter_items():
        if it.data(0, MAIN_NODE) is w.session.windows[1].items[0] or it.text(0) == "B":
            it.setSelected(True)
    assert len(w.selected_nodes()) == 2 and len(w.top_selected_nodes()) == 1
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("docs", True))
    w.lib.copy_in(w.top_selected_nodes(), None, 0)
    assert [t.title for t in disk("docs").tabs] == ["B", "x"]


def test_drag_into_main_tree_inserts_fresh_copies(win):
    w = win
    library.save("work", _named().windows[0].items[1])
    library.save("all", _named())
    w.lib.refresh(force=True)
    w.set_session(_named(), "test")
    find(w, "work", "repo").setSelected(True)
    group = w.session.windows[1].items[0]
    w.insert_copies(w.lib.selected_copies(), group, 0)
    assert group.tabs[0].url == "https://git.example/org/repo"
    w.lib.clearSelection()
    rows(w)["work"].setSelected(True)  # a whole set drags out too
    assert rows(w)["work"].flags() & Qt.ItemFlag.ItemIsDragEnabled
    w.insert_copies(w.lib.selected_copies(), None, 0)  # a group on empty space gets a window
    assert len(w.session.windows) == 3
    w.lib.clearSelection()
    rows(w)["all"].setSelected(True)
    first = w.session.windows[0]
    w.insert_copies(w.lib.selected_copies(), None, 0)  # a session's windows land at the drop point
    assert len(w.session.windows) == 5 and w.session.windows[2] is first
    assert disk("work").title == "work"  # the library is untouched


# ------------------------------------------------------------ editing in place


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


def test_an_unreadable_set_is_deletable_and_undo_restores_its_bytes(win):
    w = win
    junk = b"\xff\xfe not utf-8"
    (library.library_dir() / "junk.json").write_bytes(junk)
    w.lib.refresh(force=True)
    rows(w)["junk"].setSelected(True)
    w.lib.delete_selected()
    assert not library.exists("junk")
    w.lib.undo()
    assert raw("junk") == junk


def test_recolour_after_a_refresh_during_the_dialog(win, monkeypatch):
    w = win
    library.save("docs", _named().windows[1])
    library.save("other", _named().windows[0])
    w.lib.refresh(force=True)
    a = addr(w, "docs", "Docs")

    def dialog(*args, **k):  # while the dialog is open, another set changes and the pane re-reads
        library.save("other", _named().windows[1], force=True)
        w.poll()
        return "red", True

    monkeypatch.setattr(QInputDialog, "getItem", dialog)
    w.lib.recolour(a, w.lib.shown(a))  # the address still holds: applied, no stale-object error
    assert disk("docs").items[0].color == "red"


def test_undo_never_overwrites_a_change_made_outside_the_gui(win, monkeypatch):
    w = win
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("mine", True))
    w.set_session(_named(), "test")
    w.lib.copy_in([w.session.windows[1].items[0]], None, 0)
    library.save("mine", _named().windows[0], force=True)  # then the CLI rewrites it
    shown = []
    monkeypatch.setattr(w.lib, "status", shown.append)
    w.lib.undo()
    assert isinstance(disk("mine"), model.Window) and "changed outside" in shown[-1]
    assert len(w.lib.undo_stack) == 1  # kept


def test_an_undo_that_fails_part_way_duplicates_and_is_kept(win, monkeypatch):
    w = win
    two_sets(w)
    move(w, [addr(w, "work", "CI")], find(w, "docs", "Docs"))
    d = library.library_dir()
    real, calls = type(d).write_bytes, []

    def second_fails(self, data):
        calls.append(self.name)
        if len(calls) == 2:
            raise OSError(28, "No space left on device", str(self))
        return real(self, data)

    monkeypatch.setattr(type(d), "write_bytes", second_fails)
    shown = []
    monkeypatch.setattr(w.lib, "status", shown.append)
    w.lib.undo()
    monkeypatch.setattr(type(d), "write_bytes", real)
    assert "only partly undone" in shown[-1] and len(w.lib.undo_stack) == 1
    assert "https://ci.example/" in [t.url for t in disk("work").tabs]  # back in the source
    assert disk("docs").items[0].tabs[-1].url == "https://ci.example/"  # not yet out of the destination


# ------------------------------------------------------------ concurrent writers


def test_two_writers_on_one_set_are_serialized_and_both_changes_survive(win):
    library.save("shared", model.Window(items=[model.Tab("https://a/")]))
    inside, release = threading.Event(), threading.Event()

    def slow(sets):  # holds the lock until told to finish
        inside.set()
        release.wait(5)
        sets["shared"].items.append(model.Tab("https://from-gui/"))
        return [("shared", sets["shared"])]

    t = threading.Thread(target=lambda: library.edit(["shared"], slow))
    t.start()
    assert inside.wait(5)
    done = []

    def agent():
        def add(sets):
            return [("shared", model.Window(items=[*sets["shared"].items, model.Tab("https://from-agent/")]))]

        library.edit(["shared"], add)
        done.append(True)

    a = threading.Thread(target=agent)
    a.start()
    a.join(0.3)
    assert not done  # the second writer waits for the lock
    release.set()
    t.join(5)
    a.join(5)
    assert [t.url for t in disk("shared").items] == ["https://a/", "https://from-gui/", "https://from-agent/"]


# ------------------------------------------------------------ the rest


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
    w.lib.open_in_browser(("work",), w.lib.shown(("work",)))
    assert len(sent[-1]) == 1 and sent[-1][0].items[0].title == "work"
    w.lib.open_in_browser(("all",), w.lib.shown(("all",)))
    assert len(sent[-1]) == 2
    s = _named()
    s.windows[0].items[0].extra["tabId"] = 5
    w.set_session(s, "test")
    w.open_windows([library.template(s.windows[0])])  # what Deploy window sends
    assert sent[-1][0].items[0].extra == {}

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
    monkeypatch.setattr(LibraryTree, "ask_clash", lambda *a: None)  # Cancel
    w.lib_save()
    assert isinstance(disk("taken"), model.Window)


def clash(w, monkeypatch, choice, existing):
    """Drop the main tree's 'work' group (repo, CI) on empty space while set 'work' is ``existing``;
    answer the clash with ``choice``. Returns what ask_clash was asked."""
    library.save("work", existing)
    w.lib.refresh(force=True)
    w.set_session(_named(), "test")
    asked = []
    monkeypatch.setattr(
        LibraryTree, "ask_clash", lambda self, name, can_merge: asked.append((name, can_merge)) or choice
    )
    monkeypatch.setattr(
        QInputDialog, "getText", lambda *a, **k: pytest.fail("no name prompt before the choice")
    )
    w.lib.copy_in([w.session.windows[0].items[1]], None, 0)
    return asked


def test_a_dropped_group_whose_name_is_taken_can_merge(win, monkeypatch):
    ci = copy.deepcopy(_named().windows[0].items[1].tabs[1])
    ci.title = "CI old"  # same URL as the live CI tab: not added twice
    lib_group = model.Group(
        title="work", color="cyan", tabs=[ci, model.Tab(url="https://extra.example/", title="extra")]
    )
    assert clash(win, monkeypatch, "merge", lib_group) == [("work", True)]
    g = disk("work")
    assert [t.title for t in g.tabs] == ["CI old", "extra", "repo"] and g.color == "cyan"
    win.lib.undo()
    assert [t.title for t in disk("work").tabs] == ["CI old", "extra"]


def test_a_merge_with_nothing_new_writes_nothing(win, monkeypatch):
    clash(win, monkeypatch, "merge", _named().windows[0].items[1])
    assert [t.title for t in disk("work").tabs] == ["repo", "CI"] and not win.lib.undo_stack


def test_a_dropped_group_whose_name_is_taken_can_replace(win, monkeypatch):
    assert clash(win, monkeypatch, "replace", _named().windows[1]) == [("work", False)]  # a window: no merge
    assert [t.title for t in disk("work").tabs] == ["repo", "CI"]


def test_rename_asks_again_while_the_new_name_is_taken(win, monkeypatch):
    library.save("work 2", _named().windows[1])
    names = iter([("work 2", True), ("work 3", True)])
    answers = iter(["rename", "rename"])
    library.save("work", _named().windows[1])
    win.lib.refresh(force=True)
    win.set_session(_named(), "test")
    monkeypatch.setattr(LibraryTree, "ask_clash", lambda *a: next(answers))
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: next(names))
    win.lib.copy_in([win.session.windows[0].items[1]], None, 0)
    assert [t.title for t in disk("work 3").tabs] == ["repo", "CI"]
    assert isinstance(disk("work"), model.Window) and isinstance(disk("work 2"), model.Window)


def test_a_set_removed_during_the_clash_check_is_saved_as_new(win, monkeypatch):
    library.save("work", _named().windows[1])
    win.set_session(_named(), "test")
    real_load = library.load

    def load_after_removal(name):
        (library.library_dir() / f"{name}.json").unlink()  # another process removes it just now
        return real_load(name)

    monkeypatch.setattr(library, "load", load_after_removal)
    monkeypatch.setattr(LibraryTree, "ask_clash", lambda *a: pytest.fail("no clash left to ask about"))
    win.lib.copy_in([win.session.windows[0].items[1]], None, 0)
    assert [t.title for t in disk("work").tabs] == ["repo", "CI"]


def test_cancel_on_a_clash_changes_nothing(win, monkeypatch):
    clash(win, monkeypatch, None, _named().windows[1])
    assert isinstance(disk("work"), model.Window) and not win.lib.undo_stack


def test_the_context_menu_acts_on_addresses(win, monkeypatch):
    w = win
    library.save("docs", _named().windows[1])
    w.lib.refresh(force=True)
    actions = []
    monkeypatch.setattr(w.lib, "show_menu", lambda m, pos: actions.extend(a.text() for a in m.actions()))
    rows(w)["docs"].setExpanded(True)  # the group's row must be on screen to be right-clicked
    w.lib.menu(w.lib.visualItemRect(find(w, "docs", "Docs")).center())
    assert {"Open in browser", "Colour…", "Rename", "Delete"} <= set(actions)


def test_a_dialog_never_acts_on_an_item_that_took_the_chosen_ones_place(win, monkeypatch):
    w = win
    two = model.Window(
        items=[
            model.Group("A", "blue", tabs=[model.Tab("https://a/")]),
            model.Group("B", "green", tabs=[model.Tab("https://b/")]),
        ]
    )
    library.save("pair", two)
    w.lib.refresh(force=True)
    a = addr(w, "pair", "A")
    shown_a = w.lib.shown(a)

    def dialog(*args, **k):  # while the dialog is open, A is removed elsewhere: B takes its index
        library.save("pair", model.Window(items=[two.items[1]]), force=True)
        w.poll()
        return "red", True

    monkeypatch.setattr(QInputDialog, "getItem", dialog)
    shown = []
    monkeypatch.setattr(w.lib, "status", shown.append)
    w.lib.recolour(a, shown_a)  # captured when the menu opened
    assert disk("pair").items[0].color == "green" and "changed since it was shown" in shown[-1]

    library.save("pair", two, force=True)
    w.lib.refresh(force=True)
    chosen = [(addr(w, "pair", "A"), w.lib.shown(addr(w, "pair", "A")))]

    def question(*args):  # the same, while the delete question is open
        library.save("pair", model.Window(items=[two.items[1]]), force=True)
        w.poll()
        return QMessageBox.StandardButton.Yes

    monkeypatch.setattr(QMessageBox, "question", question)
    w.lib.delete_selected(chosen)
    assert [g.title for g in disk("pair").items] == ["B"]  # B is not deleted in A's place


def test_a_part_way_undo_can_be_finished_by_trying_again(win, monkeypatch):
    w = win
    two_sets(w)
    move(w, [addr(w, "work", "CI")], find(w, "docs", "Docs"))
    d = library.library_dir()
    real, calls = type(d).write_bytes, []

    def second_fails(self, data):
        calls.append(self.name)
        if len(calls) == 2:
            raise OSError(28, "No space left on device", str(self))
        return real(self, data)

    monkeypatch.setattr(type(d), "write_bytes", second_fails)
    shown = []
    monkeypatch.setattr(w.lib, "status", shown.append)
    w.lib.undo()
    assert "Ctrl+Z again" in shown[-1]
    monkeypatch.setattr(type(d), "write_bytes", real)  # the disk has room again
    w.lib.undo()
    assert "undid" in shown[-1] and not w.lib.undo_stack
    assert [t.url for t in disk("work").tabs] == ["https://git.example/org/repo", "https://ci.example/"]
    assert len(disk("docs").items[0].tabs) == 2


def test_rename_from_the_menu_finds_its_row_again(win, monkeypatch):
    w = win
    library.save("docs", _named().windows[1])
    library.save("other", _named().windows[0])
    w.lib.refresh(force=True)
    a = ("docs",)
    shown_docs = w.lib.shown(a)
    library.save("other", _named().windows[1], force=True)  # a poll while the menu was open
    w.poll()
    edited = []
    monkeypatch.setattr(w.lib, "editItem", lambda it, col: edited.append(it.text(0)))
    w.lib.rename_at(a, shown_docs)
    assert edited == ["docs"]  # the current row, not the deleted one
    library.save("docs", _named().windows[0], force=True)
    w.poll()
    shown = []
    monkeypatch.setattr(w.lib, "status", shown.append)
    w.lib.rename_at(a, shown_docs)
    assert edited == ["docs"] and "changed while the menu was open" in shown[-1]
