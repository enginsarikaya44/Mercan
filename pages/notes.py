from PyQt6.QtCore import Qt, QTimer, QSize
from PyQt6.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QListWidget, QListWidgetItem,
                             QPlainTextEdit, QPushButton)

from .. import theme
from ..i18n import t


class NotesPage(QWidget):
    def __init__(self, ctx, panel):
        super().__init__()
        self.ctx = ctx
        self.store = ctx.notes
        self.current = None
        root = QHBoxLayout(self)
        root.setContentsMargins(4, 2, 4, 0)
        root.setSpacing(10)

        side = QVBoxLayout()
        bar = QHBoxLayout()
        new = QPushButton(t("notes.new"))
        new.clicked.connect(self._new)
        dele = QPushButton(t("notes.delete"))
        dele.clicked.connect(self._delete)
        bar.addWidget(new)
        bar.addWidget(dele)
        side.addLayout(bar)
        self.list = QListWidget()
        self.list.setFixedWidth(210)
        self.list.currentItemChanged.connect(self._select)
        side.addWidget(self.list, 1)
        root.addLayout(side)

        self.edit = QPlainTextEdit()
        self.edit.setPlaceholderText(t("notes.placeholder"))
        self.edit.setFont(theme.ui_font(14))
        self.edit.textChanged.connect(self._changed)
        root.addWidget(self.edit, 1)
        self._title_t = QTimer(self, singleShot=True, interval=400, timeout=self._update_title)
        self._loading = False
        self.reload()

    def on_shown(self):
        if not self.store.notes:
            self._new()

    def reload(self, select=None):
        self.list.blockSignals(True)
        self.list.clear()
        for n in self.store.notes:
            it = QListWidgetItem(self._title(n))
            it.setData(Qt.ItemDataRole.UserRole, n["id"])
            it.setSizeHint(QSize(0, 34))
            self.list.addItem(it)
        self.list.blockSignals(False)
        target = select or (self.store.notes[0]["id"] if self.store.notes else None)
        for i in range(self.list.count()):
            if self.list.item(i).data(Qt.ItemDataRole.UserRole) == target:
                self.list.setCurrentRow(i)
                self._select(self.list.item(i))
                return
        self.current = None
        self._load_text("")

    def _title(self, n):
        first = n["text"].strip().split("\n", 1)[0] if n["text"].strip() else ""
        return (first[:30] + "…") if len(first) > 30 else (first or t("notes.untitled"))

    def _load_text(self, text):
        self._loading = True
        self.edit.setPlainText(text)
        self._loading = False

    def _select(self, item, _prev=None):
        if not item:
            return
        nid = item.data(Qt.ItemDataRole.UserRole)
        n = self.store.get(nid)
        self.current = nid
        self._load_text(n["text"] if n else "")

    def _new(self):
        n = self.store.new()
        self.reload(select=n["id"])
        self.edit.setFocus()

    def _delete(self):
        if self.current:
            self.store.delete(self.current)
            self.reload()

    def _changed(self):
        if self._loading:
            return
        if not self.current:
            n = self.store.new()
            self.current = n["id"]
            self.store.update(n["id"], self.edit.toPlainText())
            self.reload(select=n["id"])
            return
        self.store.update(self.current, self.edit.toPlainText())
        self._title_t.start()

    def _update_title(self):
        it = self.list.currentItem()
        n = self.store.get(self.current) if self.current else None
        if it and n:
            it.setText(self._title(n))
