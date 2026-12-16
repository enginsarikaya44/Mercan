import datetime as dt
import os
import time

from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QIcon, QPixmap
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLineEdit, QListWidget,
                             QListWidgetItem, QButtonGroup, QMenu)

from .. import theme
from ..i18n import t
from . import muted, plain_tip

FILTERS = [("all", "clip.all"), ("text", "clip.text"), ("link", "clip.links"),
           ("image", "clip.images"), ("files", "clip.files")]


def ago(ts):
    s = int(time.time() - ts)
    if s < 60:
        return f"{s}s"
    if s < 3600:
        return f"{s // 60}m"
    if s < 86400:
        return f"{s // 3600}h"
    return dt.datetime.fromtimestamp(ts).strftime("%d.%m")


class ClipboardPage(QWidget):
    def __init__(self, ctx, panel):
        super().__init__()
        self.ctx = ctx
        self.store = ctx.clipboard
        self.filter = "all"
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 2, 4, 0)
        lay.setSpacing(8)

        top = QHBoxLayout()
        self.group = QButtonGroup(self)
        for key, label in FILTERS:
            b = QPushButton(t(label))
            b.setProperty("chip", True)
            b.setCheckable(True)
            b.setChecked(key == "all")
            b.clicked.connect(lambda _=False, k=key: self._set_filter(k))
            self.group.addButton(b)
            top.addWidget(b)
        top.addStretch(1)
        self.search = QLineEdit()
        self.search.setPlaceholderText(t("clip.search"))
        self.search.setFixedWidth(150)
        self.search.textChanged.connect(self.refresh)
        top.addWidget(self.search)
        clear = QPushButton(t("clip.clear"))
        clear.clicked.connect(self.store.clear)
        top.addWidget(clear)
        lay.addLayout(top)

        self.list = QListWidget()
        self.list.setIconSize(QSize(44, 44))
        self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._menu)
        self.list.itemClicked.connect(self._copy)
        lay.addWidget(self.list, 1)
        self.empty = muted(t("clip.empty"))
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.empty)
        self.store.changed.connect(self.refresh)
        self._icons = {}
        self.refresh()

    def on_shown(self):
        self.refresh()

    def _set_filter(self, k):
        self.filter = k
        self.refresh()

    def _thumb(self, path):
        if path not in self._icons:
            pm = QPixmap(path)
            if pm.isNull():
                return theme.glyph_icon("image")
            self._icons[path] = QIcon(pm.scaled(88, 88, Qt.AspectRatioMode.KeepAspectRatio,
                                                Qt.TransformationMode.SmoothTransformation))
        return self._icons[path]

    def refresh(self):
        if not self.isVisible() and self.list.count():
            return
        q = self.search.text().strip().lower()
        self.list.clear()
        items = sorted(self.store.items, key=lambda i: (not i.get("pinned"), -i.get("ts", 0)))
        for it in items:
            k = it["kind"]
            if self.filter != "all" and k != self.filter:
                continue
            if k in ("text", "link"):
                body = " ".join(it["text"].split())
                label = body[:140] + ("…" if len(body) > 140 else "")
                icon = theme.glyph_icon("link" if k == "link" else "doc", theme.ACCENT_2)
            elif k == "image":
                label = f"{t('clip.image')}  {it.get('w', '?')}×{it.get('h', '?')}"
                body = label
                icon = self._thumb(it["path"])
            else:
                names = [os.path.basename(f) for f in it["files"]]
                body = " ".join(names)
                label = ", ".join(names[:3]) + (f"  (+{len(names) - 3})" if len(names) > 3 else "")
                icon = theme.glyph_icon("folder", theme.ACCENT_2)
            if q and q not in body.lower():
                continue
            pin = "★  " if it.get("pinned") else ""
            li = QListWidgetItem(icon, f"{pin}{label}\n{ago(it['ts'])}")
            li.setData(Qt.ItemDataRole.UserRole, it["id"])
            li.setSizeHint(QSize(0, 60))
            if k in ("text", "link"):
                li.setToolTip(plain_tip(it["text"][:600]))
            self.list.addItem(li)
        self.empty.setVisible(self.list.count() == 0)

    def _copy(self, li):
        self.store.copy(li.data(Qt.ItemDataRole.UserRole))
        self.ctx.island.collapse(force=True)
        self.ctx.island.peek(t("clip.copied"))

    def _menu(self, pos):
        li = self.list.itemAt(pos)
        if not li:
            return
        iid = li.data(Qt.ItemDataRole.UserRole)
        item = self.store.get(iid)
        m = QMenu(self)
        m.addAction(t("clip.unpin") if item and item.get("pinned") else t("clip.pin"),
                    lambda: self.store.toggle_pin(iid))
        m.addAction(t("clip.delete"), lambda: self.store.delete(iid))
        m.exec(self.list.mapToGlobal(pos))
