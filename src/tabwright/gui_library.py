"""The GUI's library pane: every named set as a tree (set > windows > groups > tabs), edited in
place. Drag within the pane moves; drag from the main tree copies in; drag into the main tree
copies out. The pane is a view: its rows hold addresses (set name and position), and every edit
is applied by library.edit to a fresh read under the library lock, so nothing the CLI or an agent
wrote meanwhile is overwritten. Ctrl+Z undoes the last edit, under the same lock."""

from __future__ import annotations

from collections.abc import Callable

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


def kids(node: Node) -> list:
    if isinstance(node, Session):
        return node.windows
    if isinstance(node, Window):
        return node.items
    return node.tabs if isinstance(node, Group) else []


def resolve(sets: dict, address: tuple, shown: Node | None) -> Node:
    """The node at ``address`` (set name, then child indexes) in freshly read ``sets``, refused
    unless it is what the pane showed there: an index can point at something else once the set
    changed elsewhere, and acting on that would edit the wrong item."""
    name, *path = address
    node = sets.get(name)
    if node is library.UNREADABLE:
        raise library.Refused(f"{name} is unreadable")
    try:
        for i in path:
            node = kids(node)[i]
    except (IndexError, TypeError):
        node = None
    if node is None or (shown is not None and node != shown):
        raise library.Refused(f"{name} changed since it was shown; the library was re-read")
    return node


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
        self.sets: dict[str, Node | None] = {}  # what is shown: for display and for checking addresses
        self.sig = None
        self.undo_stack: list[library.Step] = []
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

    def refresh(self, force: bool = False):
        S = QAbstractItemView.State
        if not force and self.state() in (S.EditingState, S.DraggingState):
            return  # mid-rename or mid-drag: re-reading would delete the editor's or the drag's rows
        sig = library.signature()
        if sig == self.sig and not force:
            return
        names, sets = [], {}  # read fully before touching the pane
        for p in sorted(library.library_dir().glob("*.json")):
            try:
                data = p.read_bytes()
            except FileNotFoundError:  # removed mid-scan
                continue
            except OSError:  # no permission, or the like: listed, not fatal to the rest
                data = b""
            try:
                node = library.template(model.loads(data.decode()))
                kind = model.KINDS[type(node)]
            except (ValueError, TypeError):  # bad JSON, bad shape, a newer version, not UTF-8, unreadable
                node, kind = None, "unreadable"
            names.append((p.stem, kind))
            sets[p.stem] = node
        expanded = {self.key(it) for it in self.items() if it.isExpanded()}
        selected = {self.key(it) for it in self.selectedItems()}
        self.sig, self.sets = sig, sets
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

    def shown(self, address: tuple) -> Node | None:
        node = self.sets.get(address[0])
        for i in address[1:]:
            node = kids(node)[i]
        return node

    # ------------------------------------------------------------ writing
    def do(self, names: list[str], change, done: str = "") -> bool:
        """Apply ``change`` through library.edit (fresh read, under the lock), record the step for
        undo, say what happened, and re-read the pane."""
        try:
            step = library.edit(sorted(set(names)), change)
        except library.Refused as e:
            self.status(f"not changed: {e}")
            step = None
        except library.Partial as e:  # written destination-first: an item may now be in both sets
            self.undo_stack.append(e.step)
            self.status(f"only partly written ({e}); an item may now be in two sets. Ctrl+Z undoes it")
            step = None
        except OSError as e:
            self.status(f"not changed: {e.strerror or e}")
            step = None
        else:
            if step:
                self.undo_stack.append(step)
            if done:
                self.status(done)
        self.refresh(force=True)
        return bool(step)

    def undo(self):
        if not self.undo_stack:
            self.status("nothing to undo in the library")
            return
        try:
            library.restore(self.undo_stack[-1])
        except library.Refused as e:
            self.status(f"not undone: {e}")
            return
        except library.Partial as e:  # some files restored: keep what remains, to retry
            self.undo_stack[-1] = e.step
            self.status(f"only partly undone ({e}); an item may be in two sets. Ctrl+Z again to finish")
            return
        except OSError as e:
            self.status(f"not undone: {e.strerror or e}; try again later")
            return
        finally:
            self.refresh(force=True)
        self.undo_stack.pop()
        self.status("undid the last library edit")

    def new_set(self, name: str, node: Node) -> bool:
        """Save ``node`` as set ``name``; if the name is taken, ask: merge, replace or rename."""
        replace = False
        while not replace and library.exists(name):
            try:
                can_merge = isinstance(node, Group) and isinstance(library.load(name), Group)
            except SystemExit:  # removed since exists(): no clash any more, check the name again
                continue
            except (
                OSError,
                ValueError,
                TypeError,
            ):  # unreadable: it can be replaced or avoided, not merged into
                can_merge = False
            choice = self.ask_clash(name, can_merge)
            if choice == "merge":
                return self.merge_into(name, node)
            if choice == "rename":
                name, ok = QInputDialog.getText(
                    self, "Rename", f"A set named {name!r} exists. Name for the new set", text=f"{name} 2"
                )
                if not ok or not name.strip():
                    return False
                name = name.strip()
            elif choice == "replace":
                replace = True
            else:
                return False

        def change(sets):
            if sets[name] is not None and not replace:
                raise library.Refused(f"a set named {name!r} appeared meanwhile")
            return [(name, node)]

        return self.do([name], change, f"saved {name}")

    def ask_clash(self, name: str, can_merge: bool) -> str | None:
        """'merge', 'replace', 'rename', or None for Cancel."""
        box = QMessageBox(
            QMessageBox.Icon.Question,
            "Name taken",
            f"The library already has a set named {name!r}.",
            QMessageBox.StandardButton.NoButton,
            self,
        )
        choices = {}
        if can_merge:
            box.setInformativeText("Merge adds the tabs it does not have yet, at the end.")
            choices[box.addButton("Merge", QMessageBox.ButtonRole.AcceptRole)] = "merge"
        choices[box.addButton("Replace", QMessageBox.ButtonRole.DestructiveRole)] = "replace"
        choices[box.addButton("Rename…", QMessageBox.ButtonRole.ActionRole)] = "rename"
        box.addButton(QMessageBox.StandardButton.Cancel)
        box.exec()
        return choices.get(box.clickedButton())

    def merge_into(self, name: str, group: Group) -> bool:
        """Append the tabs of ``group`` whose URLs set ``name`` lacks; its own tabs, order, title and
        colour stay."""

        def change(sets):
            have = sets[name]
            if not isinstance(have, Group):
                raise library.Refused(f"{name!r} is no longer a group")
            urls, before = {t.url for t in have.tabs}, len(have.tabs)
            for t in group.tabs:
                if t.url not in urls:
                    have.tabs.append(t)
                    urls.add(t.url)
            if len(have.tabs) == before:
                raise library.Refused(f"every tab is already in {name!r}")
            return [(name, have)]

        return self.do([name], change, f"merged into {name}")

    # ------------------------------------------------------------ dropping
    def target_at(self, item: QTreeWidgetItem | None, position) -> tuple[tuple | None, int]:
        """(address of the drop target, index inside it) for a drop on ``item`` at ``position``."""
        D = QAbstractItemView.DropIndicatorPosition
        if item is None:
            return None, 0
        if position == D.OnItem or item.parent() is None:
            address = self.key(item)
            return address, len(kids(self.shown(address)))
        address = self.key(item.parent())
        return address, item.parent().indexOfChild(item) + (position == D.BelowItem)

    def dropEvent(self, event):
        item = self.itemAt(event.position().toPoint())
        target, index = self.target_at(item, self.dropIndicatorPosition())
        event.ignore()  # the files are the model: nothing is moved by Qt itself
        if event.source() is None:  # from another application
            return
        if event.source() is self:
            self.move_within([a for a, _ in self.selection() if len(a) > 1], target, index)
        else:
            self.copy_in(self.main_tree_nodes(), target, index)

    def move_within(self, sources: list[tuple], target: tuple | None, index: int):
        if target is None or not sources:
            self.status("drop onto a set, a window or a group")
            return
        shown = {a: self.shown(a) for a in [*sources, target]}

        def change(sets):
            dest_node = resolve(sets, target, shown[target])
            nodes = [(a[0], resolve(sets, a, shown[a])) for a in sources]
            i, moved = index, 0
            for sname, node in nodes:
                dest = dest_list(node, dest_node)
                if dest is None or node is dest_node:
                    continue
                src = container_in(sets[sname], node)
                if src is dest and next(j for j, k in enumerate(src) if k is node) < i:
                    i -= 1
                remove(sets[sname], node)
                dest.insert(max(0, min(i, len(dest))), node)
                i, moved = i + 1, moved + 1
            if not moved:
                raise library.Refused("that cannot go there")
            touched = {a[0] for a in sources} | {target[0]}
            # the destination first: if the second write fails the item is in both sets, not neither
            return [(n, sets[n]) for n in [target[0], *sorted(touched - {target[0]})]]

        self.do([a[0] for a in sources] + [target[0]], change)

    def copy_in(self, nodes: list[Node], target: tuple | None, index: int):
        if not nodes:
            return
        copies = [library.template(n) for n in nodes]
        if target is None:  # empty space: a new set
            node = copies[0] if len(copies) == 1 else _bundle(copies)
            default = node.title if isinstance(node, Group) and node.title else model.KINDS[type(node)]
            if isinstance(node, Group) and library.exists(default):  # straight to merge/replace/rename
                self.new_set(default, node)
                return
            name, ok = QInputDialog.getText(
                self, "New set", f"Name for this {model.KINDS[type(node)]}", text=default
            )
            if ok and name:
                self.new_set(name, node)
            return
        shown = self.shown(target)

        def change(sets):
            dest_node, i, done = resolve(sets, target, shown), index, 0
            for c in copies:
                dest = dest_list(c, dest_node)
                if dest is not None:
                    dest.insert(max(0, min(i, len(dest))), c)
                    i, done = i + 1, done + 1
            if not done:
                raise library.Refused("that cannot go there")
            return [(target[0], sets[target[0]])]

        self.do([target[0]], change)

    def selected_copies(self) -> list[Node]:
        """Template copies of what is selected here, read fresh, for a drop into the main tree."""
        out = []
        for it in self.top_selected():
            address = self.key(it)
            try:
                sets = {address[0]: library.load(address[0])}
                out.append(library.template(resolve(sets, address, self.shown(address))))
            except (SystemExit, OSError, ValueError, library.Refused) as e:
                self.status(f"not copied: {e}")
        return out

    # ------------------------------------------------------------ in place
    def renamed(self, item: QTreeWidgetItem, column: int):
        if self.building or column != 0:
            return
        address, text = self.key(item), item.text(0).strip()
        name = address[0]
        if item.parent() is None:  # a set's name
            if not text or text == name:
                self.refresh(force=True)
                return
            try:
                self.undo_stack.append(library.rename(name, text))
            except (SystemExit, OSError) as e:
                self.status(f"not renamed: {getattr(e, 'strerror', None) or e}")
            self.refresh(force=True)
        elif isinstance(self.shown(address), Group):
            shown = self.shown(address)

            def change(sets):
                g = resolve(sets, address, shown)
                g.title = text
                return [(name, sets[name])]

            self.do([name], change)

    # ------------------------------------------------------------ right-click
    def menu(self, pos):
        item = self.itemAt(pos)
        m = QMenu(self)
        m.setToolTipsVisible(True)
        node = item.data(0, NODE) if item else None
        # Everything an action needs is captured now, while the menu opens: a poll may re-read the
        # pane while the menu or a dialog is open, and the rows (or what an address shows) with it.
        address = self.key(item) if item else None
        shown = self.shown(address) if item else None
        chosen = self.selection()
        if node is not None:
            m.addAction("Open in browser", lambda: self.open_in_browser(address, shown)).setToolTip(
                "Open this as a new window in the running browser; nothing else changes."
            )
            if item.parent() is None:
                m.addAction("Duplicate…", lambda: self.duplicate(address[0], shown))
            if isinstance(node, Group):
                m.addAction("Colour…", lambda: self.recolour(address, shown))
            if isinstance(node, Group) or item.parent() is None:
                m.addAction("Rename", lambda: self.rename_at(address, shown))
            m.addAction("Delete", lambda: self.delete_selected(chosen))
            m.addSeparator()
        m.addAction("New set from URLs…", self.new_from_urls)
        m.addAction("Undo last library edit", self.undo).setEnabled(bool(self.undo_stack))
        self.show_menu(m, pos)

    def show_menu(self, m: QMenu, pos):
        m.exec(self.viewport().mapToGlobal(pos))

    def selection(self) -> list[tuple[tuple, Node | None]]:
        """(address, node shown there) for each top-level selected row, in tree order."""
        return [(self.key(it), self.shown(self.key(it))) for it in self.top_selected()]

    def item_at(self, address: tuple) -> QTreeWidgetItem | None:
        return next((it for it in self.items() if self.key(it) == address), None)

    def rename_at(self, address: tuple, shown: Node | None):
        """Open the in-place editor on the row at ``address``, found again now: the menu's row may
        have been replaced by a re-read while the menu was open."""
        it = self.item_at(address)
        if it is None or self.shown(address) != shown:
            self.status("not renamed: the library changed while the menu was open")
            return
        self.editItem(it, 0)

    def open_in_browser(self, address: tuple, shown: Node | None):
        try:
            sets = {address[0]: library.load(address[0])}
            node = resolve(sets, address, shown)
        except (SystemExit, OSError, ValueError, library.Refused) as e:
            self.status(f"not opened: {e}")
            return
        self.opener(windows_of(node))

    def duplicate(self, name: str, shown: Node | None):
        new, ok = QInputDialog.getText(self, "Duplicate", "Name for the copy", text=f"{name} copy")
        if not (ok and new):
            return

        def change(sets):
            if sets[new] is not None:
                raise library.Refused(f"a set named {new!r} exists")
            return [(new, resolve(sets, (name,), shown))]

        self.do([name, new], change, f"saved {new}")

    def recolour(self, address: tuple, shown: Node | None):
        c, ok = QInputDialog.getItem(self, "Colour", "Group colour", model.GROUP_COLORS, 0, False)
        if not ok:
            return

        def change(sets):
            resolve(sets, address, shown).color = c  # refused if the group is not the one chosen
            return [(address[0], sets[address[0]])]

        self.do([address[0]], change)

    def delete_selected(self, chosen: list | None = None):
        chosen = self.selection() if chosen is None else chosen  # captured before the question
        if not chosen:
            return
        whole = [(a[0], shown) for a, shown in chosen if len(a) == 1]
        names = {n for n, _ in whole}
        inner = [(a, shown) for a, shown in chosen if len(a) > 1 and a[0] not in names]
        what = ", ".join(n for n, _ in whole) if whole else f"{len(inner)} item(s)"
        answer = QMessageBox.question(self, "Delete", f"Delete {what} from the library?")
        if answer != QMessageBox.StandardButton.Yes:
            return

        def change(sets):
            for n, shown in whole:  # a set changed since it was shown is not deleted unseen
                if sets[n] is not library.UNREADABLE and shown is not None and sets[n] != shown:
                    raise library.Refused(f"{n} changed since it was shown; the library was re-read")
            nodes = [(a[0], resolve(sets, a, shown)) for a, shown in inner]  # all, before removing any
            for n, node in nodes:
                remove(sets[n], node)
            return [(n, sets[n]) for n in sorted({a[0] for a, _ in inner})] + [(n, None) for n, _ in whole]

        self.do([a[0] for a, _ in inner] + list(names), change)

    def new_from_urls(self):
        d = NewSetDialog(self)
        if d.exec() != QDialog.DialogCode.Accepted:
            return
        node, name = d.node(), d.name.text().strip()
        if not name or node is None:
            self.status("a new set needs a name and at least one URL")
            return
        self.new_set(name, node)


def _bundle(nodes: list[Node]) -> Node:
    """Several dragged nodes as one set: windows make a session, tabs and groups a window."""
    if all(isinstance(n, Window) for n in nodes):
        return Session(windows=nodes)
    return Window(items=[t for n in nodes for t in (n.items if isinstance(n, Window) else [n])])
