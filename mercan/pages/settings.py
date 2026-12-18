from PyQt6.QtCore import Qt, QTimer, QRectF, QSize
from PyQt6.QtGui import QColor, QPainter, QLinearGradient, QPainterPath, QPen
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QComboBox, QCheckBox, QSlider,
                             QLabel, QPushButton, QApplication, QColorDialog, QAbstractButton, QButtonGroup,
                             QStackedWidget, QListWidget, QListWidgetItem, QAbstractItemView, QLineEdit)

from .. import system, theme, __version__
from ..config import SETTINGS, DATA_DIR, IS_WIN, set_autostart, restart_app
from ..i18n import t, lang
from . import muted, header

SWATCHES = ["#8B6CFF", "#33C3DB", "#4FC57A", "#FF7A59", "#FF5D8F", "#F4B740", "#7AA2FF", "#E8E8F0"]


class ThemeSwatch(QAbstractButton):
    """Temanin arka plan degradesi + vurgu noktasi."""

    def __init__(self, key):
        super().__init__()
        self.key = key
        self.setFixedSize(64, 46)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        th = theme.THEMES[key]
        self.setToolTip(th["tr"] if lang() == "tr" else th["en"])

    def paintEvent(self, _):
        th = theme.THEMES[self.key]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(2, 2, -2, -14)
        path = QPainterPath()
        path.addRoundedRect(r, 9, 9)
        g = QLinearGradient(0, r.top(), 0, r.bottom())
        g.setColorAt(0, QColor(*th["bg"][0]))
        g.setColorAt(1, QColor(*th["bg"][1]))
        p.fillPath(path, g)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(th["accent"]))
        p.drawEllipse(r.center(), 6, 6)
        p.setBrush(QColor(th["accent2"]))
        p.drawEllipse(r.center() + QRectF(0, 0, 14, 0).topRight(), 4, 4)
        pen = QPen(QColor(theme.ACCENT) if self.isChecked() else theme.ovc(50), 2 if self.isChecked() else 1)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
        p.setPen(QColor(theme.TEXT if self.isChecked() else theme.MUTED))
        p.setFont(theme.ui_font(10, bold=self.isChecked()))
        p.drawText(QRectF(0, self.height() - 13, self.width(), 13), Qt.AlignmentFlag.AlignCenter,
                   th["tr"] if lang() == "tr" else th["en"])


class ColorDot(QAbstractButton):
    def __init__(self, color):
        super().__init__()
        self.color = color
        self.setFixedSize(24, 24)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(theme.ovc(120), 2) if QColor(self.color) == QColor(theme.ACCENT) else Qt.PenStyle.NoPen)
        p.setBrush(QColor(self.color))
        p.drawEllipse(QRectF(self.rect()).adjusted(2, 2, -2, -2))


class SettingsPage(QWidget):
    SUBS = ("general", "look", "tabs", "ai")

    def __init__(self, ctx, panel):
        super().__init__()
        self.ctx = ctx
        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 0, 10, 0)
        outer.setSpacing(8)
        chips = QHBoxLayout()
        self.subgroup = QButtonGroup(self)
        for i, key in enumerate(("settings.general", "settings.look", "settings.tabs", "settings.ai")):
            b = QPushButton(t(key))
            b.setProperty("chip", True)
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, k=i: self._sub(k))
            self.subgroup.addButton(b, i)
            chips.addWidget(b)
        chips.addStretch(1)
        chips.addWidget(muted(f"Mercan {__version__}", 11))
        outer.addLayout(chips)
        self.sub = QStackedWidget()
        outer.addWidget(self.sub, 1)

        # ========================================================== GENEL
        gen = QWidget()
        root = QHBoxLayout(gen)
        root.setContentsMargins(0, 4, 0, 0)
        root.setSpacing(24)
        left = QVBoxLayout()
        left.setSpacing(10)
        row = QHBoxLayout()
        row.addWidget(QLabel(t("settings.lang")))
        self.lang = QComboBox()
        self.lang.addItem("Türkçe", "tr")
        self.lang.addItem("English", "en")
        self.lang.setCurrentIndex(0 if lang() == "tr" else 1)
        self.lang.currentIndexChanged.connect(self._lang)
        row.addWidget(self.lang)
        row.addSpacing(12)
        row.addWidget(QLabel(t("weather.unit")))
        self.unit = QComboBox()
        self.unit.addItem("°C", "C")
        self.unit.addItem("°F", "F")
        self.unit.setCurrentIndex(0 if SETTINGS.data.get("temp_unit", "C") == "C" else 1)
        self.unit.currentIndexChanged.connect(self._unit)
        row.addWidget(self.unit)
        row.addStretch(1)
        left.addLayout(row)

        self.auto = QCheckBox(t("settings.autostart"))
        self.auto.setChecked(bool(SETTINGS.data.get("autostart")))
        self.auto.setEnabled(IS_WIN)
        self.auto.toggled.connect(self._auto)
        left.addWidget(self.auto)
        self.pill_lyr = QCheckBox(t("settings.pill_lyrics"))
        self.pill_lyr.setChecked(bool(SETTINGS.data.get("pill_lyrics", True)))
        self.pill_lyr.toggled.connect(self._pill_lyrics)
        left.addWidget(self.pill_lyr)
        self.auto_fs = QCheckBox(t("settings.auto_fs"))
        self.auto_fs.setChecked(bool(SETTINGS.data.get("auto_fullscreen", True)))
        self.auto_fs.toggled.connect(lambda v: self._flag("auto_fullscreen", v))
        left.addWidget(self.auto_fs)
        self.quiet = QCheckBox(t("settings.game_quiet"))
        self.quiet.setChecked(bool(SETTINGS.data.get("game_quiet", True)))
        self.quiet.toggled.connect(lambda v: self._flag("game_quiet", v))
        left.addWidget(self.quiet)
        self.walerts = QCheckBox(t("settings.weather_alerts"))
        self.walerts.setChecked(bool(SETTINGS.data.get("weather_alerts", True)))
        self.walerts.toggled.connect(lambda v: self._flag("weather_alerts", v))
        left.addWidget(self.walerts)
        row = QHBoxLayout()
        row.addWidget(QLabel(t("settings.hover")))
        self.hover = QSlider(Qt.Orientation.Horizontal)
        self.hover.setRange(0, 800)
        self.hover.setValue(int(SETTINGS.data.get("hover_delay", 150)))
        self.hover_l = muted("", 11)
        self.hover_l.setFixedWidth(50)
        self.hover.valueChanged.connect(self._hover)
        self._hover(self.hover.value(), save=False)
        row.addWidget(self.hover, 1)
        row.addWidget(self.hover_l)
        left.addLayout(row)
        left.addStretch(1)
        root.addLayout(left, 1)

        right = QVBoxLayout()
        right.setSpacing(8)
        right.addWidget(header(t("upd.title")))
        urow = QHBoxLayout()
        self.upd_status = muted("", 11)
        urow.addWidget(self.upd_status, 1)
        self.upd_check = QPushButton(t("upd.check"))
        self.upd_check.clicked.connect(lambda: self.ctx.updater.check(silent=False))
        urow.addWidget(self.upd_check)
        self.upd_install = QPushButton(t("upd.install"))
        self.upd_install.setStyleSheet(f"QPushButton{{background: {theme.ACCENT}; color: {theme.on_accent()};}}")
        self.upd_install.clicked.connect(self.ctx.updater.install)
        urow.addWidget(self.upd_install)
        right.addLayout(urow)
        self.upd_auto = QCheckBox(t("upd.auto_check"))
        self.upd_auto.setChecked(bool(SETTINGS.data.get("auto_update", True)))
        self.upd_auto.toggled.connect(lambda v: self._flag("auto_update", v))
        self.upd_inst = QCheckBox(t("upd.auto_install"))
        self.upd_inst.setChecked(bool(SETTINGS.data.get("auto_install", True)))
        self.upd_inst.toggled.connect(lambda v: self._flag("auto_install", v))
        right.addWidget(self.upd_auto)
        right.addWidget(self.upd_inst)
        self.ctx.updater.status.connect(self._upd)
        self._upd(self.ctx.updater.state, self.ctx.updater.info)
        right.addSpacing(6)
        right.addWidget(header(t("settings.shortcuts")))
        self.hotkey = muted("", 11)
        right.addWidget(self.hotkey)
        right.addStretch(1)
        row = QHBoxLayout()
        data = QPushButton(t("settings.data"))
        data.clicked.connect(lambda: system.open_target(str(DATA_DIR)))
        row.addWidget(data)
        quit_b = QPushButton(t("settings.quit"))
        quit_b.clicked.connect(QApplication.quit)
        row.addWidget(quit_b)
        row.addStretch(1)
        right.addLayout(row)
        root.addLayout(right, 1)
        self.sub.addWidget(gen)

        # ========================================================== GORUNUM
        look = QWidget()
        root = QHBoxLayout(look)
        root.setContentsMargins(0, 4, 0, 0)
        root.setSpacing(24)
        left = QVBoxLayout()
        left.setSpacing(8)
        left.addWidget(header(t("settings.theme")))
        grid = QGridLayout()
        grid.setSpacing(6)
        current = SETTINGS.data.get("theme", "mercan")
        for i, key in enumerate(theme.THEMES):
            sw = ThemeSwatch(key)
            sw.setChecked(key == current)
            sw.clicked.connect(lambda _=False, k=key: self._theme(k))
            grid.addWidget(sw, i // 3, i % 3)
        left.addLayout(grid)
        left.addWidget(QLabel(t("settings.accent")))
        dots = QHBoxLayout()
        dots.setSpacing(4)
        for c in SWATCHES:
            d = ColorDot(c)
            d.clicked.connect(lambda _=False, cc=c: self._accent(cc))
            dots.addWidget(d)
        dots.addStretch(1)
        left.addLayout(dots)
        row = QHBoxLayout()
        pick = QPushButton(t("settings.accent_pick"))
        pick.clicked.connect(self._pick)
        reset = QPushButton(t("settings.accent_reset"))
        reset.clicked.connect(lambda: self._accent(None))
        row.addWidget(pick)
        row.addWidget(reset)
        row.addStretch(1)
        left.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(QLabel(t("settings.opacity")))
        self.opacity = QSlider(Qt.Orientation.Horizontal)
        self.opacity.setRange(70, 100)
        self.opacity.setValue(int(SETTINGS.data.get("opacity", 94)))
        self.op_l = muted(f"{self.opacity.value()}%", 11)
        self.op_l.setFixedWidth(36)
        self.opacity.valueChanged.connect(self._opacity)
        row.addWidget(self.opacity, 1)
        row.addWidget(self.op_l)
        left.addLayout(row)
        left.addStretch(1)
        root.addLayout(left, 1)

        right = QVBoxLayout()
        right.setSpacing(6)
        srow = QHBoxLayout()
        srow.addWidget(QLabel(t("settings.shape")))
        self.shape = QComboBox()
        self.shape.addItem(t("settings.shape_notch"), "notch")
        self.shape.addItem(t("settings.shape_float"), "float")
        self.shape.setCurrentIndex(max(0, self.shape.findData(SETTINGS.data.get("island_shape", "notch"))))
        self.shape.currentIndexChanged.connect(self._shape)
        srow.addWidget(self.shape, 1)
        right.addLayout(srow)
        mrow = QHBoxLayout()
        mrow.addWidget(QLabel(t("settings.monitor")))
        self.monitor = QComboBox()
        self.monitor.setToolTip(t("settings.monitor_tip"))
        self.monitor.currentIndexChanged.connect(self._monitor)
        mrow.addWidget(self.monitor, 1)
        right.addLayout(mrow)
        self._fill_monitors()
        app = QApplication.instance()
        app.screenAdded.connect(lambda *_: QTimer.singleShot(400, self._fill_monitors))
        app.screenRemoved.connect(lambda *_: QTimer.singleShot(400, self._fill_monitors))
        right.addSpacing(4)
        self.autohide = QCheckBox(t("settings.auto_hide"))
        self.autohide.setChecked(bool(SETTINGS.data.get("auto_hide", False)))
        self.autohide.toggled.connect(self._autohide)
        right.addWidget(self.autohide)
        g = QGridLayout()
        g.setContentsMargins(26, 0, 0, 0)
        g.addWidget(QLabel(t("settings.hide_style")), 0, 0)
        self.hstyle = QComboBox()
        for code, key in (("notch", "settings.hide_notch"), ("pill", "settings.hide_pill"),
                          ("line", "settings.hide_line")):
            self.hstyle.addItem(t(key), code)
        self.hstyle.setCurrentIndex(max(0, self.hstyle.findData(SETTINGS.data.get("hide_style", "notch"))))
        self.hstyle.currentIndexChanged.connect(self._hide_style)
        g.addWidget(self.hstyle, 0, 1)
        g.addWidget(QLabel(t("settings.hover_open")), 1, 0)
        self.hopen = QComboBox()
        self.hopen.addItem(t("settings.open_panel"), "panel")
        self.hopen.addItem(t("settings.open_pill"), "pill")
        self.hopen.setCurrentIndex(max(0, self.hopen.findData(SETTINGS.data.get("hover_open", "panel"))))
        self.hopen.currentIndexChanged.connect(lambda: self._flag("hover_open", self.hopen.currentData()))
        g.addWidget(self.hopen, 1, 1)
        right.addLayout(g)
        right.addSpacing(4)
        right.addWidget(header(t("settings.sizes")))
        self._slider_row(right, t("settings.pill_size"), "pill_scale", 70, 160)
        self._slider_row(right, t("settings.pill_width"), "pill_width", 70, 160)
        self._slider_row(right, t("settings.clock_size"), "clock_scale", 80, 160)
        self._slider_row(right, t("settings.notch_size"), "notch_scale", 70, 160)
        self.panel_sl, _ = self._slider_row(right, t("settings.panel_size"), "panel_scale", 80, 150, live=False)
        prow = QHBoxLayout()
        self.panel_hint = muted(t("settings.panel_hint"), 11)
        prow.addWidget(self.panel_hint, 1)
        self.restart_b = QPushButton(t("settings.restart_apply"))
        self.restart_b.clicked.connect(restart_app)
        prow.addWidget(self.restart_b)
        right.addLayout(prow)
        self._panel_changed()
        right.addStretch(1)
        root.addLayout(right, 1)
        self.sub.addWidget(look)

        # ========================================================== SEKMELER
        self.sub.addWidget(TabsEditor(ctx))

        # ========================================================== YAPAY ZEKA
        self.sub.addWidget(AISettings(ctx))

        cur = SETTINGS.data.get("settings_sub", "general")
        self._sub(self.SUBS.index(cur) if cur in self.SUBS else 0)

    def _shape(self):
        SETTINGS.data["island_shape"] = self.shape.currentData()
        SETTINGS.save()
        isl = self.ctx.island
        if isl is not None:
            isl.anim.stop()
            isl.setGeometry(isl._current_rect())
            isl.pill.update()
            isl.update()

    def _fill_monitors(self):
        from ..island import screen_id, screen_label, monitor_mode
        cur = monitor_mode()
        self.monitor.blockSignals(True)
        self.monitor.clear()
        self.monitor.addItem(t("settings.mon_primary"), "primary")
        self.monitor.addItem(t("settings.mon_follow"), "follow")
        screens = QApplication.screens()
        for i, s in enumerate(screens, 1):
            self.monitor.addItem(screen_label(s, i), screen_id(s))
        i = self.monitor.findData(cur)
        if i < 0:   # secilen ekran su an takili degil: listede yine de gorunsun
            self.monitor.addItem(t("settings.mon_missing"), cur)
            i = self.monitor.count() - 1
        self.monitor.setCurrentIndex(i)
        self.monitor.setEnabled(len(screens) > 1 or cur != "primary")
        self.monitor.blockSignals(False)

    def _monitor(self):
        val = self.monitor.currentData()
        if not val:
            return
        SETTINGS.data["monitor"] = val
        SETTINGS.save()
        isl = self.ctx.island
        if isl is not None:
            QTimer.singleShot(0, isl.apply_monitor)

    def _sub(self, i):
        self.subgroup.button(i).setChecked(True)
        self.sub.setCurrentIndex(i)
        SETTINGS.data["settings_sub"] = self.SUBS[i]
        SETTINGS.save()

    # ------------------------------------------------------------
    def preferred_height(self):
        return 440

    def on_shown(self):
        lines = []
        if getattr(self.ctx, "hotkey_name", None):
            lines.append(t("settings.hotkey", k=self.ctx.hotkey_name))
        if getattr(self.ctx, "capture_hotkey", None):
            lines.append(f"{self.ctx.capture_hotkey}  — {t('tab.capture')}")
        if getattr(self.ctx, "game_hotkey", None):
            lines.append(f"{self.ctx.game_hotkey}  — {t('game.title')}")
        if getattr(self.ctx, "ai_hotkey", None):
            lines.append(f"{self.ctx.ai_hotkey}  — {t('ai.mode_ask')}")
        self.hotkey.setText("\n".join(lines))

    def _restyle(self):
        # paneli yeniden kur; bu sayfa da yenisiyle degisir
        QTimer.singleShot(0, self.ctx.island.apply_theme)

    def _theme(self, key):
        SETTINGS.data["theme"] = key
        SETTINGS.data["accent"] = None
        SETTINGS.save()
        self._restyle()

    def _accent(self, color):
        SETTINGS.data["accent"] = color
        SETTINGS.save()
        self._restyle()

    def _pick(self):
        isl = self.ctx.island
        was = isl.pinned
        isl.pinned = True
        c = QColorDialog.getColor(QColor(theme.ACCENT), self, t("settings.accent"))
        isl.pinned = was
        if c.isValid():
            self._accent(c.name())

    def _opacity(self, v):
        self.op_l.setText(f"{v}%")
        SETTINGS.data["opacity"] = v
        SETTINGS.save()
        theme.OPACITY = int(v * 255 / 100)
        self.ctx.island.update()

    def _lang(self):
        code = self.lang.currentData()
        if code != lang():
            self.ctx.island.switch_language(code)

    def _unit(self):
        SETTINGS.data["temp_unit"] = self.unit.currentData()
        SETTINGS.save()
        if self.ctx.weather.data:
            self.ctx.weather.updated.emit(self.ctx.weather.data)

    def _slider_row(self, parent, label, key, lo, hi, live=True):
        row = QHBoxLayout()
        lab = QLabel(label)
        lab.setFixedWidth(110)
        row.addWidget(lab)
        sl = QSlider(Qt.Orientation.Horizontal)
        sl.setRange(lo, hi)
        sl.setSingleStep(5)
        sl.setPageStep(10)
        sl.setValue(int(SETTINGS.data.get(key, 100)))
        lb = muted(f"{sl.value()}%", 11)
        lb.setFixedWidth(36)

        def changed(v, key=key, lb=lb):
            v = int(round(v / 5) * 5)
            lb.setText(f"{v}%")
            SETTINGS.data[key] = v
            SETTINGS.save()
            if live:
                self.ctx.island.apply_pill_settings()
            else:
                self._panel_changed()
        sl.valueChanged.connect(changed)
        row.addWidget(sl, 1)
        row.addWidget(lb)
        parent.addLayout(row)
        return sl, lb

    def _upd(self, code, data):
        from ..updater import installed_mode
        v = __version__
        self.upd_install.setVisible(code == "available")
        self.upd_check.setEnabled(code not in ("checking", "downloading", "installing"))
        if code == "checking":
            txt = t("upd.checking")
        elif code == "none":
            txt = t("upd.none", v=v)
        elif code == "available":
            txt = t("upd.available", v=data["version"])
            if not installed_mode():
                self.upd_install.setToolTip(t("upd.source_mode"))
        elif code == "downloading":
            txt = t("upd.downloading", p=data)
        elif code == "installing":
            txt = t("upd.installing")
        elif code == "error":
            txt = t("upd.no_release") if data == "no_release" else t("upd.error", e=data)
        else:
            txt = f"Mercan {v}"
        self.upd_status.setText(txt)

    def _panel_changed(self):
        from .. import config
        pending = int(SETTINGS.data.get("panel_scale", 100)) != round(config.APPLIED_PANEL_SCALE * 100)
        self.restart_b.setVisible(pending)
        self.panel_hint.setVisible(pending)

    def _hide_style(self):
        SETTINGS.data["hide_style"] = self.hstyle.currentData()
        SETTINGS.save()
        self.ctx.island.apply_pill_settings()

    def _autohide(self, v):
        SETTINGS.data["auto_hide"] = v
        SETTINGS.save()
        self.ctx.island.apply_pill_settings()

    def _flag(self, key, v):
        SETTINGS.data[key] = v
        SETTINGS.save()

    def _pill_lyrics(self, v):
        SETTINGS.data["pill_lyrics"] = v
        SETTINGS.save()

    def _auto(self, v):
        SETTINGS.data["autostart"] = v
        SETTINGS.save()
        set_autostart(v)

    def _hover(self, v, save=True):
        self.hover_l.setText(f"{v} ms")
        if save:
            SETTINGS.data["hover_delay"] = v
            SETTINGS.save()


# ====================================================================== sekmeler
class TabsEditor(QWidget):
    """Sekmeleri surukleyerek sirala, kutucukla gizle/goster."""

    def __init__(self, ctx):
        super().__init__()
        from ..island import tab_order
        self.ctx = ctx
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(16)
        self.list = QListWidget()
        self.list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.list.setDefaultDropAction(Qt.DropAction.MoveAction)
        hidden = set(SETTINGS.data.get("tabs_hidden", []))
        for key in tab_order():
            if key == "weather":
                from ..weather import weather_icon
                icon = weather_icon("partly", True, 18)
            else:
                icon = theme.glyph_icon(key, theme.TEXT, 18)
            it = QListWidgetItem(icon, t("tab." + key))
            it.setSizeHint(QSize(0, 34))
            it.setData(Qt.ItemDataRole.UserRole, key)
            flags = it.flags() | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsDragEnabled
            if key == "settings":
                flags &= ~Qt.ItemFlag.ItemIsUserCheckable
            it.setFlags(flags)
            it.setCheckState(Qt.CheckState.Unchecked if key in hidden else Qt.CheckState.Checked)
            self.list.addItem(it)
        self.list.itemChanged.connect(lambda *_: self._changed())
        self.list.model().rowsMoved.connect(lambda *_: self._changed())
        lay.addWidget(self.list, 1)
        side = QVBoxLayout()
        up = QPushButton("▲  " + t("tabs.up"))
        up.clicked.connect(lambda: self._move(-1))
        down = QPushButton("▼  " + t("tabs.down"))
        down.clicked.connect(lambda: self._move(1))
        reset = QPushButton(t("tabs.reset"))
        reset.clicked.connect(self._reset)
        side.addWidget(up)
        side.addWidget(down)
        side.addSpacing(10)
        side.addWidget(reset)
        hint = muted(t("tabs.hint"), 11)
        hint.setWordWrap(True)
        side.addWidget(hint)
        side.addStretch(1)
        self.apply_b = QPushButton(t("tabs.apply"))
        self.apply_b.setStyleSheet(f"QPushButton{{background: {theme.ACCENT}; color: {theme.on_accent()};}}")
        self.apply_b.clicked.connect(self._apply)
        self.apply_b.hide()
        side.addWidget(self.apply_b)
        w = QWidget()
        w.setLayout(side)
        w.setFixedWidth(220)
        lay.addWidget(w)

    def _move(self, d):
        r = self.list.currentRow()
        if r < 0:
            return
        n = r + d
        if not 0 <= n < self.list.count():
            return
        it = self.list.takeItem(r)
        self.list.insertItem(n, it)
        self.list.setCurrentRow(n)
        self._changed()

    def _changed(self):
        order, hidden = [], []
        for i in range(self.list.count()):
            it = self.list.item(i)
            key = it.data(Qt.ItemDataRole.UserRole)
            order.append(key)
            if key != "settings" and it.checkState() == Qt.CheckState.Unchecked:
                hidden.append(key)
        if len(hidden) >= len(order) - 1:   # en az bir sekme acik kalsin
            hidden = hidden[:-1]
        SETTINGS.data["tabs_order"] = order
        SETTINGS.data["tabs_hidden"] = hidden
        SETTINGS.save()
        self.apply_b.show()

    def _reset(self):
        SETTINGS.data.pop("tabs_order", None)
        SETTINGS.data.pop("tabs_hidden", None)
        SETTINGS.save()
        self._apply()

    def _apply(self):
        QTimer.singleShot(0, self.ctx.island.rebuild_panel)


# ====================================================================== yapay zeka
class AISettings(QWidget):
    def __init__(self, ctx):
        super().__init__()
        from ..ai_client import KEY_PAGE
        self.ctx = ctx
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(8)
        lay.addWidget(header(t("aiset.title")))
        info = muted(t("aiset.info"), 11)
        info.setWordWrap(True)
        lay.addWidget(info)
        row = QHBoxLayout()
        row.addWidget(QLabel(t("aiset.key")))
        from ..ai_client import api_key
        self.key = QLineEdit(api_key())
        self.key.setEchoMode(QLineEdit.EchoMode.Password)
        self.key.setPlaceholderText("AIza…")
        self.key.editingFinished.connect(self._save_key)
        row.addWidget(self.key, 1)
        show = QPushButton(t("aiset.show"))
        show.setCheckable(True)
        show.toggled.connect(lambda v: self.key.setEchoMode(QLineEdit.EchoMode.Normal if v
                                                            else QLineEdit.EchoMode.Password))
        row.addWidget(show)
        get = QPushButton(t("ask.get_key"))
        get.clicked.connect(lambda: system.open_target(KEY_PAGE))
        row.addWidget(get)
        lay.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(QLabel(t("aiset.model")))
        self.model = QComboBox()
        self.model.setEditable(True)
        self.model.addItem(t("aiset.auto"), "auto")
        cur = SETTINGS.data.get("gemini_model", "auto")
        if cur and cur != "auto":
            self.model.addItem(cur, cur)
            self.model.setCurrentIndex(1)
        self.model.currentIndexChanged.connect(self._save_model)
        self.model.lineEdit().editingFinished.connect(self._save_model)
        row.addWidget(self.model, 1)
        load = QPushButton(t("aiset.load"))
        load.clicked.connect(self._load)
        row.addWidget(load)
        test = QPushButton(t("aiset.test"))
        test.clicked.connect(self._test)
        row.addWidget(test)
        lay.addLayout(row)
        self.status = muted("", 11)
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        lay.addStretch(1)
        privacy = muted(t("aiset.privacy"), 10)
        privacy.setWordWrap(True)
        lay.addWidget(privacy)
        ctx.ai.models_ready.connect(self._models)
        ctx.ai.answered.connect(self._ok)
        ctx.ai.failed.connect(self._fail)
        self._rid = None

    def _save_key(self):
        from ..ai_client import set_api_key
        set_api_key(self.key.text())
        self.ctx.ai.forget_model()

    def _save_model(self):
        txt = self.model.currentText().strip()
        val = "auto" if (not txt or txt == t("aiset.auto")) else txt
        SETTINGS.data["gemini_model"] = val
        SETTINGS.save()
        self.ctx.ai.forget_model()

    def _load(self):
        self._save_key()
        self.status.setText(t("upd.checking"))
        self.ctx.ai.load_models()

    def _models(self, names):
        if not names:
            self.status.setText(t("aiset.models_fail"))
            return
        cur = self.model.currentText()
        self.model.blockSignals(True)
        self.model.clear()
        self.model.addItem(t("aiset.auto"), "auto")
        for n in names:
            self.model.addItem(n, n)
        i = self.model.findText(cur)
        self.model.setCurrentIndex(max(0, i))
        self.model.blockSignals(False)
        self.status.setText(t("aiset.models_ok", n=len(names)))

    def _test(self):
        import uuid
        self._save_key()
        self._rid = uuid.uuid4().hex
        self.status.setText(t("ask.thinking"))
        self.ctx.ai.generate(self._rid, [("user", "Reply with just: OK")])

    def _ok(self, rid, text):
        if rid == self._rid:
            self._rid = None
            self.status.setText(t("aiset.test_ok", m=self.ctx.ai._model or SETTINGS.data.get("gemini_model", "")))

    def _fail(self, rid, err):
        if rid == self._rid:
            self._rid = None
            self.status.setText(t("ask.no_key") if err == "no_key" else f"{t('ask.error')}: {err}")
