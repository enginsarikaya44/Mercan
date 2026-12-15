from PyQt6.QtCore import Qt, QTimer, QRectF
from PyQt6.QtGui import QColor, QPainter, QLinearGradient, QPainterPath, QPen
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QComboBox, QCheckBox, QSlider,
                             QLabel, QPushButton, QApplication, QColorDialog, QAbstractButton)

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
    def __init__(self, ctx, panel):
        super().__init__()
        self.ctx = ctx
        root = QHBoxLayout(self)
        root.setContentsMargins(10, 4, 10, 0)
        root.setSpacing(24)

        # ---------------------------------------------------------- genel
        left = QVBoxLayout()
        left.setSpacing(10)
        left.addWidget(header(f"{t('settings.general')}  ·  Mercan {__version__}"))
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
        self.autohide = QCheckBox(t("settings.auto_hide"))
        self.autohide.setChecked(bool(SETTINGS.data.get("auto_hide", False)))
        self.autohide.toggled.connect(self._autohide)
        left.addWidget(self.autohide)
        row = QHBoxLayout()
        row.setContentsMargins(26, 0, 0, 0)
        row.addWidget(QLabel(t("settings.hide_style")))
        self.hstyle = QComboBox()
        self.hstyle.addItem(t("settings.hide_notch"), "notch")
        self.hstyle.addItem(t("settings.hide_line"), "line")
        self.hstyle.setCurrentIndex(0 if SETTINGS.data.get("hide_style", "notch") == "notch" else 1)
        self.hstyle.currentIndexChanged.connect(self._hide_style)
        row.addWidget(self.hstyle)
        row.addStretch(1)
        left.addLayout(row)
        self.quiet = QCheckBox(t("settings.game_quiet"))
        self.quiet.setChecked(bool(SETTINGS.data.get("game_quiet", True)))
        self.quiet.toggled.connect(lambda v: self._flag("game_quiet", v))
        left.addWidget(self.quiet)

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

        self.hotkey = muted("", 11)
        left.addWidget(self.hotkey)

        # ---- guncellemeler
        left.addSpacing(4)
        left.addWidget(header(t("upd.title")))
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
        left.addLayout(urow)
        self.upd_auto = QCheckBox(t("upd.auto_check"))
        self.upd_auto.setChecked(bool(SETTINGS.data.get("auto_update", True)))
        self.upd_auto.toggled.connect(lambda v: self._flag("auto_update", v))
        self.upd_inst = QCheckBox(t("upd.auto_install"))
        self.upd_inst.setChecked(bool(SETTINGS.data.get("auto_install", True)))
        self.upd_inst.toggled.connect(lambda v: self._flag("auto_install", v))
        left.addWidget(self.upd_auto)
        left.addWidget(self.upd_inst)
        self.ctx.updater.status.connect(self._upd)
        self._upd(self.ctx.updater.state, self.ctx.updater.info)
        left.addStretch(1)
        row = QHBoxLayout()
        data = QPushButton(t("settings.data"))
        data.clicked.connect(lambda: system.open_target(str(DATA_DIR)))
        row.addWidget(data)
        quit_b = QPushButton(t("settings.quit"))
        quit_b.clicked.connect(QApplication.quit)
        row.addWidget(quit_b)
        row.addStretch(1)
        left.addLayout(row)
        root.addLayout(left, 1)

        # ---------------------------------------------------------- gorunum
        right = QVBoxLayout()
        right.setSpacing(8)
        right.addWidget(header(t("settings.look")))
        grid = QGridLayout()
        grid.setSpacing(6)
        current = SETTINGS.data.get("theme", "mercan")
        for i, key in enumerate(theme.THEMES):
            sw = ThemeSwatch(key)
            sw.setChecked(key == current)
            sw.clicked.connect(lambda _=False, k=key: self._theme(k))
            grid.addWidget(sw, i // 3, i % 3)
        right.addLayout(grid)

        right.addWidget(QLabel(t("settings.accent")))
        dots = QHBoxLayout()
        dots.setSpacing(4)
        for c in SWATCHES:
            d = ColorDot(c)
            d.clicked.connect(lambda _=False, cc=c: self._accent(cc))
            dots.addWidget(d)
        dots.addStretch(1)
        right.addLayout(dots)
        row = QHBoxLayout()
        pick = QPushButton(t("settings.accent_pick"))
        pick.clicked.connect(self._pick)
        reset = QPushButton(t("settings.accent_reset"))
        reset.clicked.connect(lambda: self._accent(None))
        row.addWidget(pick)
        row.addWidget(reset)
        row.addStretch(1)
        right.addLayout(row)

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
        right.addLayout(row)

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

    # ------------------------------------------------------------
    def on_shown(self):
        lines = []
        if getattr(self.ctx, "hotkey_name", None):
            lines.append(t("settings.hotkey", k=self.ctx.hotkey_name))
        if getattr(self.ctx, "capture_hotkey", None):
            lines.append(f"{self.ctx.capture_hotkey}  — {t('tab.capture')}")
        if getattr(self.ctx, "game_hotkey", None):
            lines.append(f"{self.ctx.game_hotkey}  — {t('game.title')}")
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
