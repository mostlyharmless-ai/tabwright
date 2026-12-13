"""The GUI's library pane: every named set as a tree (set > windows > groups > tabs), edited in
place. Drag within the pane moves; drag from the main tree copies in; drag into the main tree
copies out. Every edit writes the affected set files at once, and Ctrl+Z undoes the last one."""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QInputDialog,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QTreeWidget,
    QTreeWidgetItem,
)

from tabwright import library, model
from tabwright.model import Group, Node, Session, Tab, Window

NODE = Qt.ItemDataRole.UserRole
SET = Qt.ItemDataRole.UserRole + 1
COLOR_HEX = {
    "grey": "#5f6368",
    "blue": "#1a73e8",
    "red": "#d93025",
    "yellow": "#f9ab00",
    "green": "#188038",
    "pink": "#d01884",
    "purple": "#a142f4",
    "cyan": "#007b83",
    "orange": "#fa903e",
}


def dest_list(node: Node, target: Node | None) -> list | None:
    """The list ``node`` goes into when dropped on ``target``: tabs into groups or windows, groups
    into windows, windows into sessions. None when that nesting is not allowed."""
    if isinstance(node, Tab):
        return (
            target.tabs if isinstance(target, Group) else target.items if isinstance(target, Window) else None
        )
    if isinstance(node, Group):
        return target.items if isinstance(target, Window) else None
    if isinstance(node, Window):
        return target.windows if isinstance(target, Session) else None
    return None


def container_in(root: Node, node: Node) -> list | None:
    """The list inside ``root`` that holds ``node`` (by identity), or None."""
    stack = [root]
    while stack:
        n = stack.pop()
        kids = (
            n.windows
            if isinstance(n, Session)
            else n.items
            if isinstance(n, Window)
            else getattr(n, "tabs", [])
        )
        if isinstance(kids, list):
            if any(k is node for k in kids):
                return kids
            stack.extend(k for k in kids if not isinstance(k, Tab))
    return None


def windows_of(node: Node) -> list[Window]:
    """What opening ``node`` in the browser makes: a session's windows, a window, or one window."""
    node = library.template(node)
    if isinstance(node, Session):
        return node.windows
    return [node] if isinstance(node, Window) else [Window(items=[node])]


def remove(root: Node, node: Node) -> None:
    """Remove ``node`` by identity: two identical tabs are equal, and list.remove would take the first."""
    c = container_in(root, node)
    del c[next(i for i, k in enumerate(c) if k is node)]


class NewSetDialog(QDialog):
    """Name, kind (group or window), group title/colour/collapsed, and URLs, one per line."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("New set from URLs")
        form = QFormLayout(self)
        self.name = QLineEdit()
        self.kind = QComboBox()
        self.kind.addItems(["group", "window"])
        self.title = QLineEdit()
        self.color = QComboBox()
        self.color.addItems(model.GROUP_COLORS)
        self.collapsed = QCheckBox("start collapsed")
        self.urls = QPlainTextEdit()
        self.urls.setPlaceholderText("one URL per line")
        for label, w in [
            ("Name", self.name),
            ("Kind", self.kind),
            ("Group title", self.title),
            ("Colour", self.color),
            ("", self.collapsed),
            ("URLs", self.urls),
        ]:
            form.addRow(label, w)
        self.kind.currentTextChanged.connect(self._kind)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def _kind(self, kind: str):
        for w in (self.title, self.color, self.collapsed):
            w.setEnabled(kind == "group")

    def node(self) -> Node | None:
        tabs = [Tab(url=u.strip()) for u in self.urls.toPlainText().splitlines() if u.strip()]
        if not tabs:
            return None
        if self.kind.currentText() == "window":
            return Window(items=tabs)
        title = self.title.text() or self.name.text()
        return Group(
            title=title, color=self.color.currentText(), collapsed=self.collapsed.isChecked(), tabs=tabs
        )


class LibraryTree(QTreeWidget):
    def __init__(self, status: Callable[[str], None], main_tree_nodes: Callable[[], list[Node]], opener):
        super().__init__()
        self.status = status
        self.main_tree_nodes = main_tree_nodes  # the main tree's selected nodes, for drops from it
        self.opener = opener  # opens a list of windows in the running browser
        self.sets: dict[str, Node | None] = {}
        self.loaded: dict[str, bytes] = {}  # each file exactly as last read: an edit needs it unchanged
        self.busy = 0  # while a dialog or an edit of ours is open, the pane does not re-read
        self.sig = None
        # one step per edit: (file, its bytes before, its bytes as the edit left it); None = no file
        self.undo_stack: list[list[tuple[Path, bytes | None, bytes | None]]] = []
        self.building = False
        self.setHeaderLabels(["Library", ""])
        self.setColumnWidth(0, 260)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setEditTriggers(
            QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed
        )
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self.menu)
        self.itemChanged.connect(self.renamed)
        QShortcut(QKeySequence.StandardKey.Undo, self, self.undo, context=Qt.ShortcutContext.WidgetShortcut)
        QShortcut(
            QKeySequence.StandardKey.Delete,
            self,
            self.delete_selected,
            context=Qt.ShortcutContext.WidgetShortcut,
        )
        self.setToolTip(
            "Named sets as plain JSON under $XDG_DATA_HOME/tabwright/library, kept as templates.\n"
            "Drag here to move within the library; drag from the main tree to copy in (onto empty space\n"
            "makes a new set); drag into the main tree to copy out. Double-click or F2 renames a set or\n"
            "a group; right-click for more; Ctrl+Z undoes the last library edit."
        )

    # ------------------------------------------------------------ reading
    def key(self, item: QTreeWidgetItem) -> tuple:
        path = []
        while item.parent():
            path.append(item.parent().indexOfChild(item))
            item = item.parent()
        return (item.data(0, SET), *reversed(path))

    @contextlib.contextmanager
    def hold(self):
        """No re-read while a dialog of ours is open: it would delete the rows the dialog acts on.
        A change made meanwhile is caught when the edit writes (see ``write``)."""
        self.busy += 1
        try:
            yield
        finally:
            self.busy -= 1

    def refresh(self, force: bool = False):
        S = QAbstractItemView.State
        if not force and (self.busy or self.state() in (S.EditingState, S.DraggingState)):
            return  # mid-dialog, mid-rename or mid-drag: re-reading would delete the rows in use
        sig = library.signature()
        if sig == self.sig and not force:
            return
        names, sets, loaded = [], {}, {}  # read fully, from the same bytes, before touching the pane
        for p in sorted(library.library_dir().glob("*.json")):
            try:
                data = _bytes(p)
            except OSError:  # no permission, or the like: listed, not fatal to the rest
                data = b""
            if data is None:
                continue
            try:
                node = library.template(model.loads(data.decode()))
                kind = model.KINDS[type(node)]
            except (ValueError, TypeError):  # bad JSON, bad shape, a newer version, not UTF-8, unreadable
                node, kind = None, "unreadable"
            names.append((p.stem, kind))
            sets[p.stem], loaded[p.stem] = node, data
        expanded = {self.key(it) for it in self.items() if it.isExpanded()}
        selected = {self.key(it) for it in self.selectedItems()}
        self.sig, self.sets, self.loaded = sig, sets, loaded
        self.building = True
        self.clear()
        for name, kind in names:
            row = QTreeWidgetItem(self.invisibleRootItem(), [name, f"({kind})"])
            row.setData(0, SET, name)
            row.setData(0, NODE, sets[name])
            row.setFlags(row.flags() | Qt.ItemFlag.ItemIsEditable)
            if sets[name] is None:
                row.setForeground(0, QColor("#888"))
                row.setFlags(row.flags() & ~(Qt.ItemFlag.ItemIsDragEnabled | Qt.ItemFlag.ItemIsDropEnabled))
                continue
            row.setFlags(row.flags() | Qt.ItemFlag.ItemIsDragEnabled)  # dragged out as a copy; never moved
            try:
                if isinstance(sets[name], Group):
                    self.style_group(row, sets[name], title_column=False)
                self.fill(row, sets[name], name)
            except (TypeError, ValueError, AttributeError):  # one bad set must not break the pane
                row.takeChildren()
                row.setText(1, "(unreadable)")
                row.setData(0, NODE, None)
                row.setForeground(0, QColor("#888"))
                row.setFlags(row.flags() & ~(Qt.ItemFlag.ItemIsDragEnabled | Qt.ItemFlag.ItemIsDropEnabled))
                sets[name] = None
        for it in self.items():
            k = self.key(it)
            it.setExpanded(k in expanded)
            it.setSelected(k in selected)
        self.building = False

    def fill(self, parent: QTreeWidgetItem, node: Node, name: str):
        kids = node.windows if isinstance(node, Session) else node.items if isinstance(node, Window) else []
        kids = node.tabs if isinstance(node, Group) else kids
        for i, k in enumerate(kids):
            if isinstance(k, Window):
                it = self.add(parent, k, name, f"Window {i}", f"{len(k.tabs())} tabs")
                self.fill(it, k, name)
            elif isinstance(k, Group):
                it = self.add(parent, k, name, k.title, f"{len(k.tabs)} tabs")
                it.setFlags(it.flags() | Qt.ItemFlag.ItemIsEditable)
                self.style_group(it, k)
                self.fill(it, k, name)
            else:
                it = self.add(parent, k, name, ("📌 " if k.pinned else "") + (k.title or k.url), k.url)
                it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsDropEnabled)

    def add(self, parent, node, name, text, col1):
        it = QTreeWidgetItem(parent, [text, col1])
        it.setData(0, NODE, node)
        it.setData(0, SET, name)
        it.setFlags(it.flags() | Qt.ItemFlag.ItemIsDragEnabled | Qt.ItemFlag.ItemIsDropEnabled)
        return it

    def style_group(self, it, g: Group, title_column: bool = True):
        it.setForeground(0, QColor(COLOR_HEX.get(g.color, "#5f6368")))
        it.setToolTip(
            0, f"group '{g.title or '(untitled)'}', {g.color}{', collapsed' if g.collapsed else ''}"
        )

    def top_selected(self) -> list[QTreeWidgetItem]:
        """The selection without items whose ancestor is selected too: acting on a group and on
        one of its own tabs would act twice, and the second time on something already gone."""
        chosen = set(map(id, self.selectedItems()))

        def covered(it):
            p = it.parent()
            while p is not None:
                if id(p) in chosen:
                    return True
                p = p.parent()
            return False

        # in tree order, not the order of clicking: a moved selection keeps its tab-strip order
        return sorted((it for it in self.selectedItems() if not covered(it)), key=self.position)

    def position(self, item: QTreeWidgetItem) -> tuple:
        path = []
        while item is not None:
            parent = item.parent() or self.invisibleRootItem()
            path.append(parent.indexOfChild(item))
            item = item.parent()
        return tuple(reversed(path))

    def items(self):
        stack = [self.invisibleRootItem()]
        while stack:
            it = stack.pop()
            for i in range(it.childCount()):
                stack.append(it.child(i))
                yield it.child(i)

    # ------------------------------------------------------------ writing
    def path(self, name: str) -> Path:
        return library.library_dir() / f"{name}.json"

    def stale(self, names, created=(), replace=()) -> list[str]:
        """Sets changed on disk since the pane read them (or created meanwhile): writing them would
        overwrite work done elsewhere. ``replace`` names were confirmed for replacing."""
        out = [n for n in names if n not in replace and _bytes(self.path(n)) != self.loaded.get(n)]
        return out + [n for n in created if n not in replace and _bytes(self.path(n)) is not None]

    def write(self, names: list[str], deleted: list[str] = (), created: list[str] = (), replace=()) -> bool:
        """Save the named sets (and remove or create files) as one undo step, only if none of them
        changed on disk since the pane read them; otherwise refuse, re-read and say which."""
        try:
            return self._write(names, deleted, created, replace)
        except OSError as e:  # unreadable or unwritable: nothing is left changed (see _write)
            self.status(f"not changed: {Path(e.filename or '').name}: {e.strerror}")
            self.refresh(force=True)
            return False
        except SystemExit as e:
            self.status(f"not changed: {e}")
            self.refresh(force=True)
            return False

    def _write(self, names, deleted, created, replace) -> bool:
        changed = self.stale([*names, *deleted], created, replace)
        if changed:
            self.status(f"not saved: {', '.join(changed)} changed outside the GUI; the library was re-read")
            self.refresh(force=True)
            return False
        step = [(self.path(n), _bytes(self.path(n))) for n in {*names, *deleted, *created}]
        try:
            for n in {*names, *created}:
                library.save(n, self.sets[n], force=True)
            for n in deleted:
                library.delete(n)
        except (OSError, SystemExit):
            # one file failed after others were written: put every file back, so a move across sets
            # is never left half done (tabs duplicated, or gone from both)
            for path, before in step:
                with contextlib.suppress(OSError):
                    if before is None:
                        path.unlink(missing_ok=True)
                    else:
                        path.write_bytes(before)
            raise
        self.record(step)
        self.refresh(force=True)
        return True

    def record(self, step: list[tuple[Path, bytes | None]]):
        self.undo_stack.append([(p, before, _bytes(p)) for p, before in step])

    def undo(self):
        if not self.undo_stack:
            self.status("nothing to undo in the library")
            return
        step = self.undo_stack[-1]
        try:
            changed = [p.stem for p, _, after in step if _bytes(p) != after]
            if changed:  # the CLI, an agent or a hand edited it since: restoring would lose that work
                self.status(f"not undone: {', '.join(changed)} changed outside the GUI since that edit")
                return
            _put([(p, before) for p, before, _ in step])  # all files, or none
        except OSError as e:
            self.status(f"not undone: {Path(e.filename or '').name}: {e.strerror}; try again later")
            self.refresh(force=True)
            return
        self.undo_stack.pop()
        self.refresh(force=True)
        self.status("undid the last library edit")

    def new_set(self, name: str, node: Node) -> bool:
        replace = ()
        if library.exists(name):
            with self.hold():
                answer = QMessageBox.question(
                    self, "Replace", f"A saved set named {name!r} exists. Replace it?"
                )
            if answer != QMessageBox.StandardButton.Yes:
                return False
            replace = (name,)
        self.sets[name] = node
        return self.write([], created=[name], replace=replace)

    # ------------------------------------------------------------ dropping
    def target_at(self, item: QTreeWidgetItem | None, position) -> tuple[Node | None, str | None, int]:
        """(target node, its set, index) for a drop on ``item`` at indicator ``position``."""
        D = QAbstractItemView.DropIndicatorPosition
        if item is None:
            return None, None, 0
        if position == D.OnItem or item.parent() is None:
            node = item.data(0, NODE)
            kids = (
                node.windows if isinstance(node, Session) else node.items if isinstance(node, Window) else []
            )
            return node, item.data(0, SET), len(node.tabs if isinstance(node, Group) else kids)
        parent = item.parent()
        return parent.data(0, NODE), item.data(0, SET), parent.indexOfChild(item) + (position == D.BelowItem)

    def dropEvent(self, event):
        item = self.itemAt(event.position().toPoint())
        target, tset, index = self.target_at(item, self.dropIndicatorPosition())
        event.ignore()  # the files are the model: nothing is moved by Qt itself
        if event.source() is None:  # from another application
            return
        if event.source() is self:
            moving = [(it.data(0, NODE), it.data(0, SET)) for it in self.top_selected() if it.parent()]
            self.move_within(moving, target, tset, index)
        else:
            self.copy_in(self.main_tree_nodes(), target, tset, index)

    def move_within(self, moving: list[tuple[Node, str]], target: Node | None, tset: str | None, index: int):
        if target is None or not moving:
            self.status("drop onto a set, a window or a group")
            return
        touched, done = {tset}, 0
        for node, sname in moving:
            dest = dest_list(node, target)
            if dest is None or node is target:
                continue
            src = container_in(self.sets[sname], node)
            if src is dest and next(i for i, k in enumerate(src) if k is node) < index:
                index -= 1
            remove(self.sets[sname], node)
            dest.insert(max(0, min(index, len(dest))), node)
            index += 1
            done += 1
            touched.add(sname)
        if done:
            self.write(sorted(touched))
        else:
            self.status(f"cannot put a {', '.join(model.KINDS[type(n)] for n, _ in moving)} there")

    def copy_in(self, nodes: list[Node], target: Node | None, tset: str | None, index: int):
        if not nodes:
            return
        copies = [library.template(n) for n in nodes]
        if target is None:  # empty space: a new set
            node = copies[0] if len(copies) == 1 else _bundle(copies)
            default = node.title if isinstance(node, Group) and node.title else model.KINDS[type(node)]
            with self.hold():
                name, ok = QInputDialog.getText(
                    self, "New set", f"Name for this {model.KINDS[type(node)]}", text=default
                )
            if ok and name:
                self.new_set(name, node)
            return
        done = 0
        for c in copies:
            dest = dest_list(c, target)
            if dest is not None:
                dest.insert(max(0, min(index, len(dest))), c)
                index += 1
                done += 1
        if done:
            self.write([tset])
        else:
            self.status(f"cannot put a {', '.join(model.KINDS[type(c)] for c in copies)} there")

    def selected_copies(self) -> list[Node]:
        """Template copies of what is selected here, for a drop into the main tree."""
        return [
            library.template(it.data(0, NODE)) for it in self.top_selected() if it.data(0, NODE) is not None
        ]

    # ------------------------------------------------------------ in place
    def renamed(self, item: QTreeWidgetItem, column: int):
        if self.building or column != 0:
            return
        name, text = item.data(0, SET), item.text(0).strip()
        if item.parent() is None:  # a set's name
            if not text or text == name:
                self.refresh(force=True)
                return
            if library.exists(text):
                self.status(f"a set named {text!r} exists")
                self.refresh(force=True)
                return
            old = self.path(name)
            try:
                if self.stale([name]):
                    self.status(f"not renamed: {name} changed outside the GUI; the library was re-read")
                    self.refresh(force=True)
                    return
                step = [(old, _bytes(old)), (self.path(text), None)]
                library.rename(name, text)
            except (OSError, SystemExit) as e:  # unreadable, or the rename failed: nothing changed
                self.status(f"not renamed: {getattr(e, 'strerror', None) or e}")
                self.refresh(force=True)
                return
            self.record(step)
            self.refresh(force=True)
        elif isinstance(item.data(0, NODE), Group):
            item.data(0, NODE).title = text
            self.write([name])

    # ------------------------------------------------------------ right-click
    def menu(self, pos):
        item = self.itemAt(pos)
        m = QMenu(self)
        m.setToolTipsVisible(True)
        node = item.data(0, NODE) if item else None
        if node is not None:
            m.addAction("Open in browser", lambda: self.open_in_browser(node)).setToolTip(
                "Open this as a new window in the running browser; nothing else changes."
            )
            if item.parent() is None:
                m.addAction("Duplicate…", lambda: self.duplicate(item.data(0, SET)))
            if isinstance(node, Group):
                m.addAction("Colour…", lambda: self.recolour(item))
            if isinstance(node, Group) or item.parent() is None:
                m.addAction("Rename", lambda: self.editItem(item, 0))
            m.addAction("Delete", self.delete_selected)
            m.addSeparator()
        m.addAction("New set from URLs…", self.new_from_urls)
        m.addAction("Undo last library edit", self.undo).setEnabled(bool(self.undo_stack))
        with self.hold():  # the chosen action runs inside exec; its row must survive a poll
            self.show_menu(m, pos)

    def show_menu(self, m: QMenu, pos):
        m.exec(self.viewport().mapToGlobal(pos))

    def open_in_browser(self, node: Node):
        self.opener(windows_of(node))

    def duplicate(self, name: str):
        with self.hold():
            new, ok = QInputDialog.getText(self, "Duplicate", "Name for the copy", text=f"{name} copy")
        if ok and new:
            self.new_set(new, library.template(self.sets[name]))

    def recolour(self, item):
        with self.hold():
            c, ok = QInputDialog.getItem(self, "Colour", "Group colour", model.GROUP_COLORS, 0, False)
        if ok:
            item.data(0, NODE).color = c
            self.write([item.data(0, SET)])

    def delete_selected(self):
        items = self.top_selected()
        sets = [it.data(0, SET) for it in items if it.parent() is None]
        inner = [(it.data(0, NODE), it.data(0, SET)) for it in items if it.parent() is not None]
        inner = [(n, s) for n, s in inner if s not in sets]
        if not items:
            return
        what = ", ".join(sets) if sets else f"{len(inner)} item(s)"
        with self.hold():
            answer = QMessageBox.question(self, "Delete", f"Delete {what} from the library?")
        if answer != QMessageBox.StandardButton.Yes:
            return
        for n, s in inner:
            remove(self.sets[s], n)
        self.write(sorted({s for _, s in inner}), deleted=sets)

    def new_from_urls(self):
        d = NewSetDialog(self)
        with self.hold():
            accepted = d.exec() == QDialog.DialogCode.Accepted
        if not accepted:
            return
        node, name = d.node(), d.name.text().strip()
        if not name or node is None:
            self.status("a new set needs a name and at least one URL")
            return
        self.new_set(name, node)


def _put(files: list[tuple[Path, bytes | None]]) -> None:
    """Give each file the given bytes (None removes it), all or none: if one fails, the files
    already changed are put back as they were, and the error is raised."""
    was = [(p, _bytes(p)) for p, _ in files]
    try:
        for p, data in files:
            if data is None:
                p.unlink(missing_ok=True)
            else:
                p.write_bytes(data)
    except OSError:
        for p, data in was:
            with contextlib.suppress(OSError):
                if data is None:
                    p.unlink(missing_ok=True)
                else:
                    p.write_bytes(data)
        raise


def _bytes(p: Path) -> bytes | None:
    try:
        return p.read_bytes()
    except FileNotFoundError:
        return None


def _bundle(nodes: list[Node]) -> Node:
    """Several dragged nodes as one set: windows make a session, tabs and groups a window."""
    if all(isinstance(n, Window) for n in nodes):
        return Session(windows=nodes)
    return Window(items=[t for n in nodes for t in (n.items if isinstance(n, Window) else [n])])
