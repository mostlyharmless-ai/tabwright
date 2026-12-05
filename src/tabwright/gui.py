"""Desktop GUI: a tree over the session model with drag-and-drop, tool context menus
from the registry, browser selection with running state and stop/start/apply, and a
library pane. Launch with ``tabwright gui``. Requires the ``gui`` extra (PySide6)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QAction, QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from tabwright import adapters, library, live, model, tools
from tabwright.adapters import snss
from tabwright.model import Group, Node, Session, Tab, Window

NODE = Qt.ItemDataRole.UserRole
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


def container_of(session: Session, node: Node) -> list | None:
    if isinstance(node, Window):
        return session.windows
    for c in tools.containers(session):
        if node in c:
            return c
    return None


def move_node(session: Session, node: Node, target: Node | None, index: int) -> bool:
    """Move ``node`` into ``target`` (None = session level for windows) at ``index``. False if illegal."""
    if isinstance(node, Window):
        dest = session.windows if target is None else None
    elif isinstance(node, Group):
        dest = target.items if isinstance(target, Window) else None
    else:
        dest = (
            target.items if isinstance(target, Window) else target.tabs if isinstance(target, Group) else None
        )
    if dest is None:
        return False
    src = container_of(session, node)
    if src is dest and src.index(node) < index:
        index -= 1
    src.remove(node)
    dest.insert(max(0, min(index, len(dest))), node)
    return True


class Tree(QTreeWidget):
    moved = Signal()

    def __init__(self, win: MainWindow):
        super().__init__()
        self.win = win
        self.setHeaderLabels(["Item", "URL"])
        self.setColumnWidth(0, 420)
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self.win.context_menu)

    def dropEvent(self, event):
        target_item = self.itemAt(event.position().toPoint())
        pos = self.dropIndicatorPosition()
        D = QAbstractItemView.DropIndicatorPosition
        if target_item is None:
            target, index = None, len(self.win.session.windows)
        elif pos == D.OnItem:
            target = target_item.data(0, NODE)
            index = len(target.items if isinstance(target, Window) else getattr(target, "tabs", []))
        else:
            parent_item = target_item.parent()
            target = parent_item.data(0, NODE) if parent_item else None
            siblings = parent_item if parent_item else self.invisibleRootItem()
            index = siblings.indexOfChild(target_item) + (1 if pos == D.BelowItem else 0)
        nodes = [it.data(0, NODE) for it in self.selectedItems()]
        ok = 0
        for node in nodes:
            if target is not None and node is target:
                continue
            if move_node(self.win.session, node, target, index):
                ok += 1
                index += 1
        event.ignore()
        if ok:
            self.win.rebuild()
        else:
            self.win.status(f"cannot drop {', '.join(model.KINDS[type(n)] for n in nodes)} there")


class Worker(QThread):
    done = Signal(object)

    def __init__(self, fn, parent: QObject):
        super().__init__(parent)
        self.fn = fn

    def run(self):
        try:
            self.done.emit(self.fn())
        except Exception as e:  # noqa: BLE001
            self.done.emit({"error": str(e)})


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("tabwright")
        self.resize(1300, 850)
        self.session = Session()
        self.data_dir: Path | None = None

        top = QHBoxLayout()
        self.browser = QComboBox()
        self.browser.addItems(sorted(adapters.BROWSERS))
        self.profile = QLineEdit("Default")
        self.profile.setFixedWidth(100)
        self.running = QLabel("")
        top.addWidget(QLabel("Browser"))
        top.addWidget(self.browser)
        top.addWidget(QLabel("Profile"))
        top.addWidget(self.profile)
        for text, slot in [
            ("Load live", self.load_live),
            ("Load (bridge)", self.load_bridge),
            ("Open file…", self.open_file),
            ("Save SNSS…", self.save_file),
            ("Stop", self.stop_browser),
            ("Stop (force)", lambda: self.stop_browser(True)),
            ("Start", self.start_browser),
            ("Apply to profile", self.apply),
            ("Apply (bridge)", self.apply_bridge),
        ]:
            b = QPushButton(text)
            b.clicked.connect(slot)
            top.addWidget(b)
            if text == "Apply to profile":
                self.apply_btn = b
        top.addWidget(self.running)
        top.addStretch()

        self.tree = Tree(self)
        self.report = QPlainTextEdit()
        self.report.setReadOnly(True)
        self.report.setMaximumBlockCount(5000)
        left = QSplitter(Qt.Orientation.Vertical)
        left.addWidget(self.tree)
        left.addWidget(self.report)
        left.setSizes([600, 200])

        self.lib = QListWidget()
        lib_box = QVBoxLayout()
        lib_box.addWidget(QLabel("Library"))
        lib_box.addWidget(self.lib)
        for text, slot in [
            ("Save selected as…", self.lib_save),
            ("Load into selected", self.lib_load),
            ("Rename", self.lib_rename),
            ("Delete", self.lib_delete),
        ]:
            b = QPushButton(text)
            b.clicked.connect(slot)
            lib_box.addWidget(b)
        lib_w = QWidget()
        lib_w.setLayout(lib_box)
        split = QSplitter()
        split.addWidget(left)
        split.addWidget(lib_w)
        split.setSizes([1000, 300])

        root = QVBoxLayout()
        root.addLayout(top)
        root.addWidget(split, 1)
        w = QWidget()
        w.setLayout(root)
        self.setCentralWidget(w)
        self.statusBar()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(2000)
        self.poll()
        self.refresh_lib()

    # ------------------------------------------------------------ state
    def status(self, msg: str):
        self.statusBar().showMessage(msg, 8000)

    def log(self, obj):
        self.report.appendPlainText(
            obj if isinstance(obj, str) else json.dumps(obj, indent=2, ensure_ascii=False)
        )

    def poll(self):
        pids = adapters.get(self.browser.currentText()).pids(self.browser.currentText(), self.data_dir)
        bridge = " + bridge" if live.socket_path(self.browser.currentText(), self.data_dir).exists() else ""
        self.running.setText(f"● running ({len(pids)}){bridge}" if pids else "○ stopped")
        self.running.setStyleSheet(f"color: {'#188038' if pids else '#888'}; font-weight: bold")
        self.apply_btn.setEnabled(not pids and bool(self.session.windows))

    def set_session(self, s: Session, origin: str):
        self.session = s
        self.rebuild()
        self.status(f"loaded {origin}: {len(s.windows)} windows, {len(s.tabs())} tabs")

    def rebuild(self):
        expanded = {id(it.data(0, NODE)) for it in self.iter_items() if it.isExpanded()}
        self.tree.clear()
        for wi, w in enumerate(self.session.windows):
            wi_item = self.add_item(
                self.tree.invisibleRootItem(), w, f"Window {wi}  ({len(w.tabs())} tabs)", ""
            )
            wi_item.setExpanded(id(w) in expanded or not expanded)
            for it in w.items:
                if isinstance(it, Group):
                    g_item = self.add_item(wi_item, it, f"[{it.title}]  ({len(it.tabs)})", "")
                    g_item.setForeground(0, QColor(COLOR_HEX.get(it.color, "#5f6368")))
                    g_item.setExpanded(id(it) in expanded)
                    for t in it.tabs:
                        self.add_tab(g_item, t)
                else:
                    self.add_tab(wi_item, it)
        self.poll()

    def add_item(self, parent, node, text, url):
        item = QTreeWidgetItem(parent, [text, url])
        item.setData(0, NODE, node)
        item.setFlags(item.flags() | Qt.ItemFlag.ItemIsDragEnabled | Qt.ItemFlag.ItemIsDropEnabled)
        return item

    def add_tab(self, parent, t: Tab):
        item = self.add_item(parent, t, ("📌 " if t.pinned else "") + (t.title or t.url), t.url)
        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsDropEnabled)
        item.setToolTip(1, t.url)
        return item

    def iter_items(self):
        stack = [self.tree.invisibleRootItem()]
        while stack:
            it = stack.pop()
            for i in range(it.childCount()):
                c = it.child(i)
                yield c
                stack.append(c)

    def selected_nodes(self) -> list[Node]:
        return [it.data(0, NODE) for it in self.tree.selectedItems()]

    # ------------------------------------------------------------ source / sink
    def load_live(self):
        b = self.browser.currentText()
        try:
            self.set_session(adapters.get(b).read_profile(b, self.profile.text(), self.data_dir), "profile")
        except SystemExit as e:
            self.status(str(e))

    def load_bridge(self):
        """Snapshot the running browser through the companion extension."""
        try:
            self.set_session(live.snapshot(self.browser.currentText(), self.data_dir), "bridge")
        except SystemExit as e:
            self.status(str(e))

    def apply_bridge(self):
        """Reconcile the running browser to the tree: tabs absent from it are closed."""
        b = self.browser.currentText()
        n = len(self.session.tabs())
        q = QMessageBox.question(self, "Apply live", f"Make the running {b} match this tree ({n} tabs)?")
        if q != QMessageBox.StandardButton.Yes:
            return
        try:
            self.set_session(live.apply(self.session, b, self.data_dir), "bridge")
            self.status("applied live")
        except SystemExit as e:
            self.status(str(e))

    def open_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open session or saved set")
        if not path:
            return
        if path.endswith(".json"):
            node = model.loads(Path(path).read_text())
            s = (
                node
                if isinstance(node, Session)
                else Session(windows=[node] if isinstance(node, Window) else [Window(items=[node])])
            )
        else:
            s = adapters.get(self.browser.currentText()).read(Path(path), browser=self.browser.currentText())
        self.set_session(s, Path(path).name)

    def save_file(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save SNSS session file", "Session_out")
        if path:
            snss.write_commands(path, snss.build(self.session))
            self.status(f"wrote {path}")

    def stop_browser(self, force=False):
        b = self.browser.currentText()
        if (
            not force
            and QMessageBox.question(
                self,
                "Stop",
                f"Stop {b}? A graceful stop lets it rewrite its session "
                "files first; use Stop (force) when it is hung.",
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        ps = adapters.get(b).stop(b, self.data_dir, force=force)
        self.status(f"stopped {ps}" if ps else f"{b} not running")
        self.poll()

    def start_browser(self):
        pid = adapters.get(self.browser.currentText()).start(self.browser.currentText(), self.data_dir)
        self.status(f"started pid {pid}")

    def apply(self):
        b = self.browser.currentText()
        if adapters.get(b).pids(b, self.data_dir):
            self.status(f"{b} is running; stop it first")
            return
        n = len(self.session.windows)
        if (
            QMessageBox.question(
                self,
                "Apply",
                f"Write {n} window(s) into the {b} profile '{self.profile.text()}' and "
                "mark it for restore on next start?",
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        out = adapters.get(b).apply(self.session, b, self.profile.text(), self.data_dir)
        self.status(f"wrote {out.name}; {b} will offer to restore it")

    # ------------------------------------------------------------ tools
    def context_menu(self, pos):
        nodes = self.selected_nodes()
        if not nodes:
            return
        menu = QMenu(self)
        kinds = {model.KINDS[type(n)] for n in nodes}
        if len(kinds) == 1:
            kind = kinds.pop()
            for t in tools.REGISTRY.values():
                if kind in t.scopes:
                    a = QAction(("✎ " if t.transform else "⌕ ") + t.name, self)
                    a.triggered.connect(lambda _=False, t=t, nodes=nodes: self.run_tool(t, nodes))
                    menu.addAction(a)
            menu.addSeparator()
            if kind == "group":
                menu.addAction("Rename group…", lambda: self.rename_group(nodes[0]))
                menu.addAction("Ungroup", lambda: self.ungroup(nodes))
            if kind == "tab" and len(nodes) > 1:
                menu.addAction("Group selected tabs…", lambda: self.group_tabs(nodes))
        menu.addAction("New window", self.new_window)
        if kinds <= {"tab", "group"}:
            menu.addAction("Colour…", lambda: self.color_nodes(nodes))
        menu.addAction(f"Drop {len(nodes)} item(s)", lambda: self.drop(nodes))
        menu.exec(self.tree.viewport().mapToGlobal(pos))

    def run_tool(self, t: tools.Tool, nodes: list[Node]):
        opts = {}
        for flag, kw in t.options.items():
            name = flag.lstrip("-").replace("-", "_")
            if "choices" in kw:
                v, ok = QInputDialog.getItem(self, t.name, name, [str(c) for c in kw["choices"]], 0, False)
            else:
                v, ok = QInputDialog.getText(self, t.name, name, text=str(kw.get("default", "")))
            if not ok:
                return
            opts[name] = kw.get("type", str)(v) if v != "" else kw.get("default")
        if t.transform or t.name != "check-urls":
            for n in nodes:
                r = t.fn(n, **opts)
                self.log(r["text"] if "text" in r else {"tool": t.name, "scope": model.KINDS[type(n)], **r})
            if t.transform:
                self.rebuild()
            return
        self.status("checking URLs…")
        worker = Worker(lambda: [t.fn(n, **opts) for n in nodes], self)
        worker.done.connect(lambda r: (self.log(r), self.status("check-urls done")))
        worker.start()

    def color_nodes(self, nodes: list[Node]):
        c, ok = QInputDialog.getItem(self, "Colour", "Group colour", model.GROUP_COLORS, 0, False)
        if not ok:
            return
        for n in nodes:
            tools.color(self.session, self.path_of(n), c)
        self.rebuild()

    def path_of(self, node: Node) -> str:
        for wi, w in enumerate(self.session.windows):
            if node is w:
                return f"w{wi}"
            for ii, it in enumerate(w.items):
                if node is it:
                    return f"w{wi}/g{ii}" if isinstance(it, Group) else f"w{wi}/t{w.tabs().index(it)}"
                if isinstance(it, Group) and node in it.tabs:
                    return f"w{wi}/g{ii}/t{it.tabs.index(node)}"
        raise KeyError("node not in session")

    def drop(self, nodes: list[Node]):
        for n in nodes:
            c = container_of(self.session, n)
            if c is not None and n in c:
                c.remove(n)
        self.rebuild()

    def new_window(self):
        self.session.windows.append(Window())
        self.rebuild()

    def rename_group(self, g: Group):
        title, ok = QInputDialog.getText(self, "Rename group", "Title", text=g.title)
        if ok:
            g.title = title
            self.rebuild()

    def ungroup(self, groups: list[Node]):
        for g in groups:
            for w in self.session.windows:
                if g in w.items:
                    i = w.items.index(g)
                    w.items[i : i + 1] = g.tabs
        self.rebuild()

    def group_tabs(self, tabs: list[Node]):
        title, ok = QInputDialog.getText(self, "New group", "Title")
        if not ok:
            return
        first = container_of(self.session, tabs[0])
        for t in tabs:
            container_of(self.session, t).remove(t)
        host = next((w for w in self.session.windows if first is w.items), None)
        if host is None:  # tabs came from a group: put the new group beside it
            host = next(w for w in self.session.windows for g in w.groups() if g.tabs is first)
        host.items.append(Group(title=title, tabs=tabs))
        self.rebuild()

    # ------------------------------------------------------------ library
    def refresh_lib(self):
        self.lib.clear()
        for name, kind in library.names():
            self.lib.addItem(f"{name}  ({kind})")

    def lib_selected(self) -> str | None:
        it = self.lib.currentItem()
        return it.text().rsplit("  (", 1)[0] if it else None

    def lib_save(self):
        nodes = self.selected_nodes()
        node = nodes[0] if len(nodes) == 1 else self.session
        name, ok = QInputDialog.getText(self, "Save as", f"Name for this {model.KINDS[type(node)]}")
        if ok and name:
            library.save(name, node)
            self.refresh_lib()
            self.status(f"saved {name}")

    def lib_load(self):
        name = self.lib_selected()
        if not name:
            return
        node = library.load(name)
        sel = self.selected_nodes()
        target = sel[0] if sel else None
        if isinstance(node, Session):
            self.session.windows.extend(node.windows)
        elif isinstance(node, Window) or target is None:
            self.session.windows.append(node if isinstance(node, Window) else Window(items=[node]))
        elif not move_node_into(node, target):
            self.status(f"cannot load a {model.KINDS[type(node)]} into a {model.KINDS[type(target)]}")
            return
        self.rebuild()

    def lib_rename(self):
        old = self.lib_selected()
        if old:
            new, ok = QInputDialog.getText(self, "Rename", "New name", text=old)
            if ok and new:
                library.rename(old, new)
                self.refresh_lib()

    def lib_delete(self):
        name = self.lib_selected()
        if (
            name
            and QMessageBox.question(self, "Delete", f"Delete saved set {name!r}?")
            == QMessageBox.StandardButton.Yes
        ):
            library.delete(name)
            self.refresh_lib()


def move_node_into(node: Node, target: Node) -> bool:
    if isinstance(target, Window) and isinstance(node, (Group, Tab)):
        target.items.append(node)
    elif isinstance(target, Group) and isinstance(node, Tab):
        target.tabs.append(node)
    else:
        return False
    return True


def main(argv=None) -> int:
    app = QApplication(argv or sys.argv)
    win = MainWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
