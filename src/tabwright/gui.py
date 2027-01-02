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
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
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

from tabwright import adapters, gui_port, library, live, model, tools
from tabwright.adapters import snss
from tabwright.gui_library import LibraryTree, dest_list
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
        if model.contains(c, node):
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
    if src is dest and model.index_of(src, node) < index:
        index -= 1
    model.remove(src, node)
    dest.insert(max(0, min(index, len(dest))), node)
    return True


class Tree(QTreeWidget):
    moved = Signal()

    def __init__(self, win: MainWindow):
        super().__init__()
        self.win = win
        self.setHeaderLabels(["Item", "Last used", "URL"])
        self.headerItem().setToolTip(0, "Window, group or tab; groups are drawn in their colour.")
        self.headerItem().setToolTip(
            1,
            "When you last looked at the tab, from the companion's usage log and the browser's own record.\n"
            "Hover for how often, for how long, and its score (see `tabwright usage`).",
        )
        self.headerItem().setToolTip(2, "The tab's URL.")
        self.setColumnWidth(0, 420)
        self.setColumnWidth(1, 80)
        # DragDrop rather than InternalMove, so sets can be dragged in from the library pane
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self.win.context_menu)
        self.dragging = False

    def startDrag(self, actions):
        self.dragging = True  # QDrag.exec runs its own event loop, holding nodes of this tree
        try:
            super().startDrag(actions)
        finally:
            self.dragging = False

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
        if event.source() is not self:
            event.ignore()
            if event.source() is self.win.lib:
                self.win.insert_copies(self.win.lib.selected_copies(), target, index)
            return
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
        self.used: dict[int, dict] = {}  # usage per tab, by id(), for the "Last used" column
        self.used_now = 0
        self.data_dir: Path | None = None
        self.staged_before: list[Session] = []  # trees an agent's stage replaced, newest last
        self.port = None  # a QLocalServer once start_port succeeds

        top = QHBoxLayout()
        self.browser = QComboBox()
        self.browser.addItems(sorted(adapters.BROWSERS))
        self.browser.setToolTip(
            "Which browser the Load, Stop, Start and Apply buttons act on.\n"
            "Chromium family: brave, chrome, chromium, edge, vivaldi. Firefox family: firefox, tor."
        )
        self.profile = QLineEdit("Default")
        self.profile.setFixedWidth(100)
        self.profile.setToolTip(
            "Profile to read and write.\nChromium: the profile directory name (Default, Profile 1…).\n"
            "Firefox: a profile name from profiles.ini; Default picks the default-marked one."
        )
        self.running = QLabel("")
        self.running.setToolTip(
            "Whether the selected browser is running (polled every 2 s).\n"
            "'+ bridge' means the companion extension is connected, so Load (bridge) and Apply (bridge) work."
        )
        top.addWidget(QLabel("Browser"))
        top.addWidget(self.browser)
        top.addWidget(QLabel("Profile"))
        top.addWidget(self.profile)
        for text, slot, tip in [
            (
                "Load live",
                self.load_live,
                (
                    "Read the newest session file of the selected profile.\nWorks whether the browser is "
                    "running or not; while it runs the file may lag a little behind the real tab strip."
                ),
            ),
            (
                "Load (bridge)",
                self.load_bridge,
                (
                    "Snapshot the running browser through the companion extension: exact live state,\n"
                    "including window geometry and tab ids. Needs '+ bridge' in the status label."
                ),
            ),
            (
                "Open file…",
                self.open_file,
                "Open a saved session (SNSS, Firefox jsonlz4) or a model JSON file.",
            ),
            (
                "Save SNSS…",
                self.save_file,
                (
                    "Write the tree to a session file in the selected browser's native format,\n"
                    "without touching any profile."
                ),
            ),
            (
                "Stop",
                self.stop_browser,
                (
                    "Ask the browser to quit (SIGTERM). It rewrites its session files on the way out.\n"
                    "Required before Apply to profile."
                ),
            ),
            (
                "Stop (force)",
                lambda: self.stop_browser(True),
                (
                    "Kill the browser (SIGKILL). Use when it is hung: session files stay exactly as on disk,\n"
                    "so nothing half-written replaces them."
                ),
            ),
            ("Start", self.start_browser, "Launch the selected browser on the selected profile."),
            (
                "Apply to profile",
                self.apply,
                (
                    "Write the tree into the stopped browser's profile as a new session and mark it for restore.\n"
                    "On next start the browser offers (or performs) the restore. Refused while the browser runs."
                ),
            ),
            (
                "Apply (bridge)",
                self.apply_bridge,
                (
                    "Make the running browser match the tree, live: tabs are moved, grouped and created;\n"
                    "live tabs missing from the tree are closed. Asks for confirmation first."
                ),
            ),
        ]:
            b = QPushButton(text)
            b.clicked.connect(slot)
            b.setToolTip(tip)
            top.addWidget(b)
            if text == "Apply to profile":
                self.apply_btn = b
        self.undo_stage_btn = QPushButton("Undo staging")
        self.undo_stage_btn.clicked.connect(self.undo_stage)
        self.undo_stage_btn.setToolTip(
            "Put back the tree as it was before the last session an agent staged through the GUI port,\n"
            "discarding the staged tree and any edits made to it since. Repeat to step further back."
        )
        self.undo_stage_btn.setEnabled(False)
        top.addWidget(self.undo_stage_btn)
        top.addWidget(self.running)
        self.port_label = QLabel("")  # filled by start_port: whether agents can reach this GUI
        top.addWidget(self.port_label)
        top.addStretch()

        self.tree = Tree(self)
        self.tree.setToolTip(
            "Windows > groups > tabs, in tab-strip order.\n"
            "Drag to reorder: tabs into windows or groups, groups between windows.\n"
            "Right-click for tools, colour, grouping, save as set and drop.\n"
            "Changes stay in the tree until you Apply."
        )
        self.lib = LibraryTree(self.status, self.top_selected_nodes, self.open_windows)
        split = QSplitter()
        split.addWidget(self.tree)
        split.addWidget(self.lib)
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
        self.poll()  # also fills the library pane

    # ------------------------------------------------------------ state
    def status(self, msg: str):
        self.statusBar().showMessage(msg, 8000)

    def show_report(self, title: str, reports: list) -> QDialog:
        """Show tool reports in a non-modal dialog; each report is text or JSON-able data."""
        text = "\n\n".join(
            r if isinstance(r, str) else json.dumps(r, indent=2, ensure_ascii=False) for r in reports
        )
        dlg = QDialog(self)
        dlg.setWindowTitle(title)
        dlg.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        box = QPlainTextEdit(text)
        box.setReadOnly(True)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(dlg.reject)
        lay = QVBoxLayout(dlg)
        lay.addWidget(box)
        lay.addWidget(buttons)
        dlg.resize(640, 420)
        dlg.show()
        return dlg

    def poll(self):
        self.lib.refresh()  # re-reads only when the folder changed (the CLI, an agent, by hand)
        pids = adapters.get(self.browser.currentText()).pids(self.browser.currentText(), self.data_dir)
        bridge = " + bridge" if live.socket_path(self.browser.currentText(), self.data_dir).exists() else ""
        self.running.setText(f"● running ({len(pids)}){bridge}" if pids else "○ stopped")
        self.running.setStyleSheet(f"color: {'#188038' if pids else '#888'}; font-weight: bold")
        self.apply_btn.setEnabled(not pids and bool(self.session.windows))

    def set_session(self, s: Session, origin: str):
        self.session = s
        try:  # once per session, not per rebuild: it reads the whole usage log
            now = tools.now_ms()
            rows, _ = tools.usage_rows(s, s, now)
            self.used = {id(r["node"]): r for r in rows}
            self.used_now = now
        except (OSError, SystemExit):
            self.used = {}
        self.rebuild()
        self.status(f"loaded {origin}: {len(s.windows)} windows, {len(s.tabs())} tabs")

    # ------------------------------------------------------------ agent port
    def start_port(self, path: Path | None = None) -> bool:
        """Listen for agents (see gui_port). Refused, leaving the other GUI alone, when one
        already answers on the path."""
        p = str(path or gui_port.socket_path())
        try:  # imported here: a QtNetwork that fails to load costs the port, not the GUI
            from PySide6.QtNetwork import QLocalServer, QLocalSocket
        except ImportError as e:
            return self._port_off(f"QtNetwork failed to load: {e}")
        probe = QLocalSocket()
        probe.connectToServer(p)
        if probe.waitForConnected(300):
            probe.disconnectFromServer()
            return self._port_off(f"another tabwright gui listens on {p}")
        QLocalServer.removeServer(p)  # a stale socket file left by a GUI that died
        self.port = QLocalServer(self)
        self.port.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        if not self.port.listen(p):
            why = self.port.errorString()
            self.port = None
            return self._port_off(why)
        self.port.newConnection.connect(self._port_accept)
        self.port_label.setText("⇄ agent port")
        self.port_label.setStyleSheet("color: #188038")
        self.port_label.setToolTip(
            f"Agents can read and stage this tree: `tabwright gui get` / `gui stage`.\n{p}"
        )
        return True

    def _port_off(self, why: str) -> bool:
        # A lasting mark, not only a status message: an agent's `gui get` would otherwise
        # report that no GUI is listening while this one is open.
        self.port_label.setText("agent port off")
        self.port_label.setStyleSheet("color: #888")
        self.port_label.setToolTip(f"Agents cannot reach this GUI: {why}")
        self.status(f"agent port not started: {why}")
        return False

    def _port_accept(self):
        while self.port and self.port.hasPendingConnections():
            conn = self.port.nextPendingConnection()
            buf = bytearray()

            def read(conn=conn, buf=buf):
                buf += bytes(conn.readAll().data())
                if not buf.endswith(b"\n"):
                    return
                try:
                    reply = self.port_handle(json.loads(buf))
                except Exception as e:  # noqa: BLE001 - any bad request is answered, not raised
                    reply = {"ok": False, "error": str(e)}
                conn.write(json.dumps(reply).encode() + b"\n")
                conn.flush()
                conn.disconnectFromServer()

            conn.readyRead.connect(read)
            conn.disconnected.connect(conn.deleteLater)

    def port_handle(self, msg: dict) -> dict:
        op = msg.get("op")
        if op == "get":
            return {"ok": True, "session": model.to_dict(self.session), "staged": len(self.staged_before)}
        if op == "stage":
            s = model.from_dict(msg["session"])
            if not isinstance(s, Session):
                raise ValueError(f"stage needs a session, got a {type(s).__name__.lower()}")
            if QApplication.activeModalWidget() or QApplication.activePopupWidget() or self.tree.dragging:
                # A dialog, menu or drag runs its own event loop and acts on the current tree once
                # answered (an Apply confirmation applies it): never swap the tree underneath one.
                raise ValueError("the GUI is busy with a dialog, menu or drag; stage again once it is done")
            prev = self.session
            try:
                self.set_session(s, "staged by agent")
            except Exception:
                self.set_session(prev, "the tree from before a failed stage")
                raise
            self.staged_before.append(prev)
            self.undo_stage_btn.setEnabled(True)
            note = f": {msg['note']}" if msg.get("note") else ""
            self.status(
                f"staged by agent{note}: {len(s.windows)} windows, {len(s.tabs())} tabs. "
                "Review, then Apply (bridge), or Undo staging"
            )
            return {"ok": True, "windows": len(s.windows), "tabs": len(s.tabs())}
        raise ValueError(f"unknown op {op!r}: expected get or stage")

    def undo_stage(self):
        if not self.staged_before:
            return
        self.set_session(self.staged_before.pop(), "the tree from before staging")
        self.undo_stage_btn.setEnabled(bool(self.staged_before))

    def rebuild(self):
        expanded = {id(it.data(0, NODE)) for it in self.iter_items() if it.isExpanded()}
        self.tree.clear()
        for wi, w in enumerate(self.session.windows):
            wi_item = self.add_item(
                self.tree.invisibleRootItem(), w, f"Window {wi}  ({len(w.tabs())} tabs)", ""
            )
            geo = w.geometry
            wi_item.setToolTip(
                0,
                f"w{wi}: {len(w.tabs())} tabs in {len(w.groups())} groups, "
                f"{sum(isinstance(i, Tab) for i in w.items)} loose\n"
                + (
                    f"geometry {geo['width']}×{geo['height']} at ({geo['x']}, {geo['y']}), {geo['state']}"
                    if geo
                    else "geometry: browser default"
                ),
            )
            wi_item.setExpanded(id(w) in expanded or not expanded)
            for ii, it in enumerate(w.items):
                if isinstance(it, Group):
                    g_item = self.add_item(wi_item, it, f"[{it.title}]  ({len(it.tabs)})", "")
                    g_item.setForeground(0, QColor(COLOR_HEX.get(it.color, "#5f6368")))
                    g_item.setToolTip(
                        0,
                        f"w{wi}/g{ii}: group '{it.title or '(untitled)'}', {it.color}"
                        f"{', collapsed' if it.collapsed else ''}, {len(it.tabs)} tabs",
                    )
                    g_item.setExpanded(id(it) in expanded)
                    for t in it.tabs:
                        self.add_tab(g_item, t)
                else:
                    self.add_tab(wi_item, it)
        self.poll()

    def add_item(self, parent, node, text, url):
        item = QTreeWidgetItem(parent, [text, "", url])
        item.setData(0, NODE, node)
        item.setFlags(item.flags() | Qt.ItemFlag.ItemIsDragEnabled | Qt.ItemFlag.ItemIsDropEnabled)
        return item

    def add_tab(self, parent, t: Tab):
        item = self.add_item(parent, t, ("📌 " if t.pinned else "") + (t.title or t.url), t.url)
        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsDropEnabled)
        tip = f"{t.title}\n{t.url}" + ("\npinned" if t.pinned else "") + ("\nactive tab" if t.active else "")
        item.setToolTip(0, tip)
        item.setToolTip(2, tip)
        if r := self.used.get(id(t)):
            item.setText(1, tools.ago(r["last_used"], self.used_now))
            item.setToolTip(1, f"{r['uses']} looks, {r['focus_s'] // 60} min in all, score {r['score']:.2f}")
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

    def top_selected_nodes(self) -> list[Node]:
        """The selection without nodes whose ancestor is selected too, so a group dragged with one
        of its own tabs is copied once."""
        chosen = set(map(id, self.tree.selectedItems()))

        def covered(it):
            while (it := it.parent()) is not None:
                if id(it) in chosen:
                    return True
            return False

        def position(it):
            path = []
            while it is not None:
                path.append((it.parent() or self.tree.invisibleRootItem()).indexOfChild(it))
                it = it.parent()
            return tuple(reversed(path))

        kept = sorted((it for it in self.tree.selectedItems() if not covered(it)), key=position)
        return [it.data(0, NODE) for it in kept]  # in tree order, whatever order they were clicked in

    # ------------------------------------------------------------ source / sink
    def load_live(self):
        b = self.browser.currentText()
        try:
            s = adapters.get(b).read_profile(b, self.profile.text(), self.data_dir)
            s.extra["usage_key"] = live.key(b, self.data_dir)  # the same profile's usage log
            self.set_session(s, "profile")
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
            try:
                after = live.apply(self.session, b, self.data_dir)
            except SystemExit as e:
                # Only the close guard (ours or the companion's) is worth a second question: the
                # tree never saw some open tabs. Any other failure is reported as it is.
                if "refused: applying would close" not in str(e):
                    raise
                q = QMessageBox.question(self, "Apply live", f"{e}\n\nClose them and apply anyway?")
                if q != QMessageBox.StandardButton.Yes:
                    raise
                after = live.apply(self.session, b, self.data_dir, replace=True)
            self.set_session(after, "bridge")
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
        if self.tree.itemAt(pos) is None:  # empty space means the whole session
            self.tree.clearSelection()
        nodes = self.selected_nodes()
        menu = QMenu(self)
        menu.setToolTipsVisible(True)
        if not nodes:
            menu.addAction("Save session as set…", self.lib_save).setToolTip(
                "Save every window as a named set in the library."
            )
            menu.addAction("New window", self.new_window).setToolTip("Add an empty window at the end.")
            menu.exec(self.tree.viewport().mapToGlobal(pos))
            return
        kinds = {model.KINDS[type(n)] for n in nodes}
        if len(kinds) == 1:
            kind = kinds.pop()
            for t in tools.REGISTRY.values():
                if kind in t.scopes:
                    a = QAction(("✎ " if t.transform else "⌕ ") + t.name, self)
                    a.setToolTip(
                        f"{t.help}\n{'Changes the tree' if t.transform else 'Report only'}; "
                        f"scope: {', '.join(t.scopes)}."
                    )
                    a.triggered.connect(lambda _=False, t=t, nodes=nodes: self.run_tool(t, nodes))
                    menu.addAction(a)
            menu.addSeparator()
            if kind == "group":
                menu.addAction("Rename group…", lambda: self.rename_group(nodes[0])).setToolTip(
                    "Change the group's title."
                )
                menu.addAction("Ungroup", lambda: self.ungroup(nodes)).setToolTip(
                    "Dissolve the group; its tabs stay in place as loose tabs."
                )
            if kind == "tab" and len(nodes) > 1:
                menu.addAction("Group selected tabs…", lambda: self.group_tabs(nodes)).setToolTip(
                    "Put the selected tabs into a new group at the position of the first one."
                )
            if kind == "window" and len(nodes) == 1:
                menu.addAction(
                    "Deploy window", lambda: self.open_windows([library.template(nodes[0])])
                ).setToolTip(
                    "Open a copy of this window in the running browser, as a new window.\n"
                    "Only this window is sent; nothing else in the browser changes, and the tree is not applied."
                )
        menu.addAction("New window", self.new_window).setToolTip("Add an empty window at the end.")
        if kinds <= {"tab", "group"}:
            menu.addAction("Colour…", lambda: self.color_nodes(nodes)).setToolTip(
                "Set a group's colour. A loose tab becomes a one-tab group so it can carry a colour."
            )
        if len(nodes) == 1:
            menu.addAction("Save as set…", self.lib_save).setToolTip(
                "Save this node as a named set in the library.\n"
                "Dragging it onto empty library space does the same."
            )
        menu.addAction(f"Drop {len(nodes)} item(s)", lambda: self.drop(nodes)).setToolTip(
            "Remove from the tree. Nothing closes in the browser until you Apply."
        )
        menu.exec(self.tree.viewport().mapToGlobal(pos))

    def run_tool(self, t: tools.Tool, nodes: list[Node]):
        opts = {}
        for flag, kw in t.options.items():
            name = flag.lstrip("-").replace("-", "_")
            if "choices" in kw:
                none = [""] if kw.get("default") is None else []  # an optional choice: blank is "not given"
                v, ok = QInputDialog.getItem(
                    self, t.name, name, none + [str(c) for c in kw["choices"]], 0, False
                )
            else:
                v, ok = QInputDialog.getText(self, t.name, name, text=str(kw.get("default", "")))
            if not ok:
                return
            opts[name] = kw.get("type", str)(v) if v != "" else kw.get("default")
        if t.transform or t.name != "check-urls":
            reports = []
            for n in nodes:
                try:
                    r = t.fn(n, session=self.session, **opts)
                except SystemExit as e:  # a tool's refusal (a scope it does not cover) is a note, not the end
                    self.status(f"{t.name}: {e}")
                    return
                reports.append(r["text"] if "text" in r else {"scope": model.KINDS[type(n)], **r})
            if t.transform:  # the tree shows the change; the report is a one-line note
                self.rebuild()
                brief = [{k: v for k, v in r.items() if not isinstance(v, (list, dict))} for r in reports]
                self.status(f"{t.name}: " + "; ".join(json.dumps(b, ensure_ascii=False) for b in brief))
            else:
                self.show_report(t.name, reports)
            return
        self.status("checking URLs…")
        worker = Worker(lambda: [t.fn(n, session=self.session, **opts) for n in nodes], self)
        worker.done.connect(lambda r: (self.show_report(t.name, [r]), self.status("check-urls done")))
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
                    if isinstance(it, Group):
                        return f"w{wi}/g{ii}"
                    return f"w{wi}/t{model.index_of(w.tabs(), it)}"
                if isinstance(it, Group) and model.contains(it.tabs, node):
                    return f"w{wi}/g{ii}/t{model.index_of(it.tabs, node)}"
        raise KeyError("node not in session")

    def drop(self, nodes: list[Node]):
        for n in nodes:
            c = container_of(self.session, n)
            if c is not None and model.contains(c, n):
                model.remove(c, n)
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
                if model.contains(w.items, g):
                    i = model.index_of(w.items, g)
                    w.items[i : i + 1] = g.tabs
        self.rebuild()

    def group_tabs(self, tabs: list[Node]):
        title, ok = QInputDialog.getText(self, "New group", "Title")
        if not ok:
            return
        first = container_of(self.session, tabs[0])
        for t in tabs:
            model.remove(container_of(self.session, t), t)
        host = next((w for w in self.session.windows if first is w.items), None)
        if host is None:  # tabs came from a group: put the new group beside it
            host = next(w for w in self.session.windows for g in w.groups() if g.tabs is first)
        host.items.append(Group(title=title, tabs=tabs))
        self.rebuild()

    # ------------------------------------------------------------ library
    def lib_save(self):
        nodes = self.selected_nodes()
        node = nodes[0] if len(nodes) == 1 else self.session
        name, ok = QInputDialog.getText(self, "Save as", f"Name for this {model.KINDS[type(node)]}")
        if ok and name and self.lib.new_set(name, library.template(node)):
            self.status(f"saved {name}")

    def insert_copies(self, copies: list[Node], target: Node | None, index: int):
        """Drop library copies into the tree: windows and sessions become windows; a group or tab
        dropped on empty space gets a window of its own."""
        done = 0
        for c in copies:
            if isinstance(c, Session):  # its windows go where it was dropped, in order
                at = max(0, min(index, len(self.session.windows)))
                self.session.windows[at:at] = c.windows
                index = at + len(c.windows)
            elif target is None:
                w = c if isinstance(c, Window) else Window(items=[c])
                self.session.windows.insert(max(0, min(index, len(self.session.windows))), w)
                index += 1
            elif (dest := dest_list(c, target)) is not None:
                dest.insert(max(0, min(index, len(dest))), c)
                index += 1
            else:
                continue
            done += 1
        if done:
            self.rebuild()
        else:
            self.status("cannot put that there")

    def open_windows(self, windows: list[Window]):
        """Open windows in the running browser through the companion; nothing else changes."""
        try:
            r = live.open_windows(windows, self.browser.currentText(), self.data_dir)
        except SystemExit as e:
            msg = str(e)
            if "unknown op open" in msg:
                msg = "the companion predates Open in browser (0.1.4): reload the extension"
            self.status(msg)
            return
        self.status(f"opened {len(r['windows'])} window(s), {r['tabs']} tab(s), {r['groups']} group(s)")


def main(argv=None) -> int:
    app = QApplication(argv or sys.argv)
    win = MainWindow()
    win.start_port()
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
