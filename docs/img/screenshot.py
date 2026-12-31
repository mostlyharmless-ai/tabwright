"""Render docs/img/gui.png from synthetic data (no real tabs): QT_QPA_PLATFORM=offscreen uv run --extra gui python docs/img/screenshot.py docs/img/gui.png"""

import os
import sys
import tempfile
from pathlib import Path

os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp()
from PySide6.QtWidgets import QApplication

app = QApplication(sys.argv)
from tabwright import library, model
from tabwright.gui import MainWindow

T, G, W = model.Tab, model.Group, model.Window


def g(title, color, pages, collapsed=False):
    return G(title, color, collapsed, [T(f"https://{u}", t) for t, u in pages])


session = model.Session(
    browser="brave",
    windows=[
        W(
            items=[
                T("https://mail.example.com/inbox", "Inbox (3)", active=True),
                g(
                    "research",
                    "blue",
                    [
                        ("Attention Is All You Need", "arxiv.org/abs/1706.03762"),
                        ("Retrieval-augmented generation survey", "arxiv.org/abs/2312.10997"),
                        ("Notes: reading list", "notes.example.com/reading"),
                    ],
                ),
                g(
                    "project",
                    "green",
                    [
                        ("tabwright · GitHub", "github.com/mostlyharmless-ai/tabwright"),
                        ("Issues · tabwright", "github.com/mostlyharmless-ai/tabwright/issues"),
                        ("CI runs", "github.com/mostlyharmless-ai/tabwright/actions"),
                    ],
                ),
                g(
                    "travel",
                    "orange",
                    [
                        ("Flights to Lisbon", "flights.example.com/lis"),
                        ("Lisbon guide", "guide.example.com/lisbon"),
                    ],
                    collapsed=True,
                ),
            ],
            geometry={"x": 0, "y": 0, "width": 1600, "height": 1000, "state": "maximized"},
        ),
        W(
            items=[
                g(
                    "docs",
                    "purple",
                    [
                        ("Python docs: pathlib", "docs.python.org/3/library/pathlib.html"),
                        ("Qt for Python", "doc.qt.io/qtforpython-6/"),
                        ("Model Context Protocol", "modelcontextprotocol.io"),
                    ],
                ),
                T("https://news.example.com", "Morning news"),
            ]
        ),
    ],
)
library.save("reading", session.windows[0].items[1])
library.save(
    "dashboards",
    W(
        items=[
            g(
                "dashboards",
                "red",
                [("Grafana", "grafana.example.com"), ("Status page", "status.example.com")],
            )
        ]
    ),
)
library.save("lisbon trip", session.windows[0].items[3])
import time

NOW = 1_767_225_600_000
time.time = lambda: NOW / 1000  # a fixed "now", so a re-render is identical
# days since each tab was last used, in tree order: the "Last used" column
ages = [0.01, 2, 9, 41, 0.2, 1, 3, 60, 75, 5, 12, 0.05, 1.5]
for tab, days in zip(session.tabs(), ages, strict=True):
    tab.extra["lastAccessed"] = int(NOW - days * 86400_000)
w = MainWindow()
w.resize(1360, 640)
w.set_session(session, "bridge")
for it in w.iter_items():
    it.setExpanded(it.parent() is None or it.text(0).startswith(("[research", "[docs", "[project")))
w.lib.refresh(force=True)
for it in w.lib.items():
    it.setExpanded(
        it.data(0, 0x0101) in ("reading", "dashboards")
        and it.parent() is None
        or (it.parent() is not None and it.data(0, 0x0101) == "dashboards")
    )
w.running.setText("● running (1) + bridge")
w.start_port(Path(tempfile.mkdtemp()) / "gui.sock")  # a scratch socket: the indicator shows on
w.undo_stage_btn.setEnabled(True)
w.statusBar().showMessage(
    "staged by agent: file 3 tabs into research: 2 windows, 13 tabs. Review, then Apply (bridge), or Undo staging"
)
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QSplitter

for sp in w.findChildren(QSplitter):
    sp.setSizes([820, 520] if sp.orientation() == Qt.Orientation.Horizontal else [470, 90])
w.tree.setColumnWidth(0, 330)
w.lib.setColumnWidth(0, 290)
w.show()
app.processEvents()
w.grab().save(sys.argv[1])
print("saved", sys.argv[1])
