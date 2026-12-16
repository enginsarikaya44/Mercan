import urllib.parse

from PyQt6.QtCore import Qt, QEvent, QTimer, QSize
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLineEdit, QListWidget, QListWidgetItem

from .. import theme, system
from ..i18n import t
from ..search_index import calc
from . import muted, plain_tip

KIND_GLYPH = {"app": "app", "setting": "settings", "file": "doc", "folder": "folder",
              "calc": "calc", "web": "web", "conv": "calc"}


class SearchPage(QWidget):
    def __init__(self, ctx, panel):
        super().__init__()
        self.ctx = ctx
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 4, 6, 0)
        lay.setSpacing(8)
        self.input = QLineEdit()
        self.input.setPlaceholderText(t("search.placeholder"))
        self.input.setFont(theme.ui_font(16))
        self.input.setMinimumHeight(44)
        self.input.textChanged.connect(self._schedule)
        self.input.returnPressed.connect(self._run_current)
        self.input.installEventFilter(self)
        lay.addWidget(self.input)
        self.list = QListWidget()
        self.list.setIconSize(QSize(20, 20))
        self.list.itemActivated.connect(self._run)
        self.list.itemClicked.connect(self._run)
        lay.addWidget(self.list, 1)
        self.status = muted("", 11)
        lay.addWidget(self.status)
        self._t = QTimer(self, singleShot=True, interval=90, timeout=self._refresh)
        ctx.converter.rates_ready.connect(self._refresh)

    def focus_input(self):
        self.input.setFocus()
        self.input.selectAll()

    def on_shown(self):
        self.focus_input()

    def eventFilter(self, obj, e):
        if obj is self.input and e.type() == QEvent.Type.KeyPress:
            if e.key() in (Qt.Key.Key_Down, Qt.Key.Key_Up):
                n = self.list.count()
                if n:
                    step = 1 if e.key() == Qt.Key.Key_Down else -1
                    self.list.setCurrentRow((self.list.currentRow() + step) % n)
                return True
        return super().eventFilter(obj, e)

    def _schedule(self):
        self._t.start()

    def _add(self, kind, title, sub, payload):
        it = QListWidgetItem(theme.glyph_icon(KIND_GLYPH.get(kind, "doc"), theme.ACCENT_2), f"{title}\n{sub}")
        it.setData(Qt.ItemDataRole.UserRole, (kind, payload))
        it.setSizeHint(QSize(0, 54))
        it.setToolTip(plain_tip(payload))
        self.list.addItem(it)

    def _refresh(self):
        q = self.input.text().strip()
        self.list.clear()
        if not q:
            self.status.setText("" if self.ctx.search.ready else t("search.indexing"))
            return
        r = calc(q)
        if r is not None:
            self._add("calc", f"= {r}", t("search.calc"), r)
        cv = self.ctx.converter.query(q)
        if cv:
            text, value, note = cv
            if note == "loading":
                self._add("conv", text, t("conv.rates_loading"), "")
            else:
                sub = t("search.calc") if note == "unit" else f"{note}  ·  {t('search.calc')}"
                self._add("conv", text, sub, value)
        names = {"app": t("search.app"), "setting": t("search.setting"),
                 "file": t("search.file"), "folder": t("search.folder")}
        for e in self.ctx.search.query(q):
            sub = names.get(e["kind"], "")
            if e["kind"] in ("file", "folder"):
                sub += "  ·  " + e["target"]
            self._add(e["kind"], e["name"], sub, e["target"])
        self._add("web", t("search.web", q=q), "Google", q)
        self.list.setCurrentRow(0)
        self.status.setText("" if self.ctx.search.ready else t("search.indexing"))

    def _run_current(self):
        it = self.list.currentItem()
        if it:
            self._run(it)

    def _run(self, item):
        kind, payload = item.data(Qt.ItemDataRole.UserRole)
        self.input.clear()
        self.ctx.island.collapse(force=True)
        if kind == "conv":
            if payload:
                QGuiApplication.clipboard().setText(payload)
                self.ctx.island.peek(t("clip.copied"))
        elif kind == "calc":
            QGuiApplication.clipboard().setText(payload)
            self.ctx.island.peek(t("clip.copied"))
        elif kind == "web":
            system.open_target("https://www.google.com/search?q=" + urllib.parse.quote(payload))
        else:
            system.open_target(payload)
