import os

from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QIcon, QPixmap, QGuiApplication
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QToolButton, QListWidget, QListWidgetItem,
                             QListView, QPushButton, QMenu)

from .. import theme, system
from ..capture import shots_dir
from ..i18n import t
from . import muted, header, plain_tip


class CapturePage(QWidget):
    def __init__(self, ctx, panel):
        super().__init__()
        self.ctx = ctx
        self.cap = ctx.capture
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 2, 4, 0)
        lay.setSpacing(8)
        row = QHBoxLayout()
        row.setSpacing(8)
        for key, glyph, fn in (("cap.area", "screenshot", self.cap.area), ("cap.full", "app", self.cap.full),
                               ("cap.window", "doc", self.cap.window), ("cap.delay", "timer", self.cap.delayed)):
            b = QToolButton()
            b.setProperty("tile", True)
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            b.setIcon(theme.glyph_icon(glyph, theme.TEXT, 24))
            b.setIconSize(QSize(24, 24))
            b.setText(t(key))
            b.setFont(theme.ui_font(11))
            b.setFixedSize(150, 70)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, f=fn: f())
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)
        self.hint = muted("", 11)
        lay.addWidget(self.hint)

        h = QHBoxLayout()
        h.addWidget(header(t("cap.recent")))
        h.addStretch(1)
        folder = QPushButton(t("cap.folder"))
        folder.clicked.connect(lambda: system.open_target(str(shots_dir())))
        h.addWidget(folder)
        lay.addLayout(h)
        self.list = QListWidget()
        self.list.setViewMode(QListView.ViewMode.IconMode)
        self.list.setIconSize(QSize(140, 80))
        self.list.setGridSize(QSize(154, 98))
        self.list.setMovement(QListView.Movement.Static)
        self.list.setResizeMode(QListView.ResizeMode.Adjust)
        self.list.itemDoubleClicked.connect(lambda i: system.open_target(i.data(Qt.ItemDataRole.UserRole)))
        self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._menu)
        lay.addWidget(self.list, 1)
        self.empty = muted(t("cap.empty"))
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.empty)
        self._thumbs = {}
        self.cap.saved.connect(self._saved)

    def on_shown(self):
        k = getattr(self.ctx, "capture_hotkey", None)
        self.hint.setText(t("cap.hint", k=k or "—"))
        self.refresh()

    def _saved(self, _path):
        self.refresh()

    def refresh(self):
        self.list.clear()
        files = self.cap.recent()
        for f in files:
            key = (f, os.path.getmtime(f))
            if key not in self._thumbs:
                pm = QPixmap(f).scaled(280, 160, Qt.AspectRatioMode.KeepAspectRatio,
                                       Qt.TransformationMode.SmoothTransformation)
                self._thumbs[key] = QIcon(pm)
            it = QListWidgetItem(self._thumbs[key], os.path.basename(f)[7:23].replace("_", " "))
            it.setData(Qt.ItemDataRole.UserRole, f)
            it.setToolTip(plain_tip(f))
            self.list.addItem(it)
        self.empty.setVisible(not files)

    def _menu(self, pos):
        it = self.list.itemAt(pos)
        if not it:
            return
        f = it.data(Qt.ItemDataRole.UserRole)
        m = QMenu(self)
        m.addAction(t("cap.open"), lambda: system.open_target(f))
        m.addAction(t("cap.copy"), lambda: QGuiApplication.clipboard().setPixmap(QPixmap(f)))
        m.addAction(t("shelf.reveal"), lambda: system.reveal_in_folder(f))
        m.addAction(t("cap.delete"), lambda: (os.remove(f), self.refresh()))
        m.exec(self.list.mapToGlobal(pos))
