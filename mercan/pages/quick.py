import threading

from PyQt6.QtCore import Qt, QTimer, QSize, pyqtSignal
from PyQt6.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QGridLayout, QLabel, QSlider,
                             QToolButton, QFrame)

from .. import theme, system
from ..i18n import t
from . import muted


class Card(QFrame):
    def __init__(self):
        super().__init__()
        self.setStyleSheet(theme.card_style("Card"))


class QuickPage(QWidget):
    brightness_read = pyqtSignal(object)

    def __init__(self, ctx, panel):
        super().__init__()
        self.ctx = ctx
        root = QHBoxLayout(self)
        root.setContentsMargins(4, 4, 4, 0)
        root.setSpacing(14)

        left = QVBoxLayout()
        left.setSpacing(10)
        # ses
        c1 = Card()
        l1 = QVBoxLayout(c1)
        l1.setContentsMargins(14, 12, 14, 12)
        h = QHBoxLayout()
        self.vol_icon = QToolButton()
        self.vol_icon.setFont(theme.icon_font(15))
        self.vol_icon.setText(theme.glyph("volume"))
        self.vol_icon.setToolTip(t("quick.mute"))
        self.vol_icon.clicked.connect(self._toggle_mute)
        h.addWidget(self.vol_icon)
        h.addWidget(QLabel(t("volume")))
        h.addStretch(1)
        self.vol_l = muted("", 11)
        h.addWidget(self.vol_l)
        l1.addLayout(h)
        self.vol = QSlider(Qt.Orientation.Horizontal)
        self.vol.setRange(0, 100)
        self.vol.valueChanged.connect(self._vol)
        l1.addWidget(self.vol)
        left.addWidget(c1)
        # parlaklik
        c2 = Card()
        l2 = QVBoxLayout(c2)
        l2.setContentsMargins(14, 12, 14, 12)
        h = QHBoxLayout()
        ic = QLabel(theme.glyph("brightness"))
        ic.setFont(theme.icon_font(15))
        h.addWidget(ic)
        h.addWidget(QLabel(t("brightness")))
        h.addStretch(1)
        self.br_l = muted("", 11)
        h.addWidget(self.br_l)
        l2.addLayout(h)
        self.br = QSlider(Qt.Orientation.Horizontal)
        self.br.setRange(0, 100)
        self.br.valueChanged.connect(self._br_label)
        self.br.sliderReleased.connect(lambda: system.set_brightness_async(self.br.value()))
        l2.addWidget(self.br)
        left.addWidget(c2)
        self.battery = muted("", 12)
        left.addWidget(self.battery)
        left.addStretch(1)
        root.addLayout(left, 5)

        grid = QGridLayout()
        grid.setSpacing(8)
        self.tiles = {}
        defs = [
            ("wifi", "quick.wifi", True), ("bluetooth", "quick.bluetooth", True),
            ("airplane", "quick.airplane", False), ("screenshot", "quick.screenshot", False),
            ("lock", "quick.lock", False), ("taskmgr", "quick.taskmgr", False),
            ("nightlight", "quick.nightlight", False), ("energy", "quick.energy", False),
            ("game", "quick.game", True),
        ]
        for i, (key, label, checkable) in enumerate(defs):
            b = QToolButton()
            b.setProperty("tile", True)
            b.setCheckable(checkable)
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            b.setIcon(theme.glyph_icon(key, theme.TEXT, 22))
            b.setIconSize(QSize(22, 22))
            b.setText(t(label))
            b.setFont(theme.ui_font(10))
            b.setFixedSize(106, 76)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda checked=False, k=key: self._tile(k, checked))
            grid.addWidget(b, i // 3, i % 3)
            self.tiles[key] = b
        gw = QVBoxLayout()
        gw.addLayout(grid)
        gw.addStretch(1)
        root.addLayout(gw, 6)

        self._setting = False
        ctx.worker.radios_changed.connect(self._radios)
        self.brightness_read.connect(self._brightness)

    # ------------------------------------------------------------
    def on_shown(self):
        self._setting = True
        v = system.get_volume()
        self.vol.setEnabled(v is not None)
        if v is not None:
            self.vol.setValue(v)
            self.vol_l.setText(f"{v}%")
        self.vol_icon.setText(theme.glyph("mute" if system.get_mute() else "volume"))
        self._setting = False
        threading.Thread(target=lambda: self.brightness_read.emit(system.get_brightness()),
                         daemon=True).start()
        bat = system.battery()
        if bat:
            txt = t("quick.battery", p=bat[0])
            if bat[1]:
                txt += " · " + t("quick.charging")
            self.battery.setText(txt)
        else:
            self.battery.setText("")
        self.ctx.worker.refresh_radios()
        g = self.tiles["game"]
        g.blockSignals(True)
        g.setChecked(self.ctx.game.manual)
        g.blockSignals(False)

    def _brightness(self, b):
        self.br.setEnabled(b is not None)
        if b is not None:
            if not self.br.isSliderDown():
                self.br.setValue(b)
            self.br.setToolTip("")
        else:
            self.br_l.setText("—")
            self.br.setToolTip(t("quick.no_brightness"))

    def _vol(self, v):
        self.vol_l.setText(f"{v}%")
        if not self._setting:
            system.set_volume(v)

    def _br_label(self, v):
        self.br_l.setText(f"{v}%")

    def _toggle_mute(self):
        m = not system.get_mute()
        system.set_mute(m)
        self.vol_icon.setText(theme.glyph("mute" if m else "volume"))

    def _radios(self, state):
        for k in ("wifi", "bluetooth"):
            b = self.tiles[k]
            b.blockSignals(True)
            b.setChecked(bool(state.get(k)))
            b.blockSignals(False)

    def _tile(self, key, checked):
        if key in ("wifi", "bluetooth"):
            self.ctx.worker.set_radio(key, checked)
        elif key == "airplane":
            system.open_target("ms-settings:network-airplanemode")
        elif key == "screenshot":
            self.ctx.capture.area()
        elif key == "lock":
            system.lock_workstation()
        elif key == "taskmgr":
            system.open_target("taskmgr.exe")
        elif key == "nightlight":
            system.open_target("ms-settings:nightlight")
        elif key == "energy":
            system.open_target("ms-settings:batterysaver")
        elif key == "game":
            self.ctx.game.set_manual(checked)
