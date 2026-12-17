import urllib.parse

from PyQt6.QtCore import Qt, QEvent, QTimer, QSize
from PyQt6.QtGui import QGuiApplication, QIcon
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLineEdit, QListWidget, QListWidgetItem

from .. import theme, system
from ..i18n import t
from ..search_index import calc
from . import muted, plain_tip
from ..favicons import cached as cached_favicon
from ..shell_icons import cache_key

# Ayarlar sonuclari Windows Ayarlar uygulamasinin kendi simgesini kullanir
SETTINGS_APP = "shell:AppsFolder\\windows.immersivecontrolpanel_cw5n1h2txyewy!microsoft.windows.immersivecontrolpanel"
ICON_ROLE = Qt.ItemDataRole.UserRole + 1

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
        self.list.setIconSize(QSize(26, 26))
        self.list.itemActivated.connect(self._run)
        self.list.itemClicked.connect(self._run)
        lay.addWidget(self.list, 1)
        self.status = muted("", 11)
        lay.addWidget(self.status)
        self._t = QTimer(self, singleShot=True, interval=90, timeout=self._refresh)
        ctx.converter.rates_ready.connect(self._refresh)
        ctx.shell_icons.ready.connect(self._icon_ready)
        ctx.favicons.loaded.connect(lambda d: self._refresh() if d == "google.com" and self.isVisible() else None)
        ctx.favicons.ensure(["google.com"])

    def focus_input(self):
        self.input.setFocus()
        self.input.selectAll()

    def on_shown(self):
        self.focus_input()
        if self.ctx.search.ready and not getattr(self, "_warmed", False):
            # Uygulama simgelerini bir kez onceden yukle: sonraki aramalarda aninda gorunur
            self._warmed = True
            self.ctx.shell_icons.prefetch([(e["target"], "app") for e in self.ctx.search.entries
                                           if e["kind"] == "app"] + [(SETTINGS_APP, "app")])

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

    def _icon_for(self, kind, payload):
        """Sonucun kendi simgesi (uygulama, dosya turu, klasor, Ayarlar, Google); yoksa None + bekleyen anahtar."""
        if kind == "web":
            p = cached_favicon("google.com")
            return (QIcon(str(p)) if p else None), None
        target = {"setting": SETTINGS_APP}.get(kind, payload)
        if kind not in ("app", "file", "folder", "setting"):
            return None, None
        skind = "app" if kind == "setting" else kind
        icon = self.ctx.shell_icons.get(target, skind)
        return icon, (None if icon is not None else cache_key(target, skind))

    def _add(self, kind, title, sub, payload):
        icon, wait_key = self._icon_for(kind, payload)
        it = QListWidgetItem(icon or theme.glyph_icon(KIND_GLYPH.get(kind, "doc"), theme.ACCENT_2), f"{title}\n{sub}")
        it.setData(Qt.ItemDataRole.UserRole, (kind, payload))
        it.setData(ICON_ROLE, wait_key)
        it.setSizeHint(QSize(0, 54))
        it.setToolTip(plain_tip(payload))
        self.list.addItem(it)

    def _icon_ready(self, key):
        """Arka planda alinan simge geldi: bu simgeyi bekleyen satirlari guncelle."""
        if not self.isVisible():
            return
        for i in range(self.list.count()):
            it = self.list.item(i)
            if it.data(ICON_ROLE) == key:
                kind, payload = it.data(Qt.ItemDataRole.UserRole)
                icon, _ = self._icon_for(kind, payload)
                if icon is not None:
                    it.setIcon(icon)
                it.setData(ICON_ROLE, None)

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
