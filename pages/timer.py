import re

from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import QPainter, QPen, QColor
from PyQt6.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QGridLayout, QPushButton, QLineEdit,
                             QStackedWidget, QButtonGroup, QListWidget, QListWidgetItem, QAbstractButton)

from .. import theme
from ..i18n import t
from ..timer import fmt_clock
from . import muted

PRESETS = [60, 180, 300, 600, 900, 1500, 2700, 3600]


def preset_label(sec):
    if sec >= 3600:
        return t("timer.h", n=sec // 3600)
    return t("timer.m", n=sec // 60)


def parse_duration(text):
    """'7:30' -> 450, '12' -> 720 (dakika), '1:05:00' -> 3900, '90s' -> 90, '1h' -> 3600."""
    s = text.strip().lower().replace(",", ".")
    if not s:
        return None
    if ":" in s:
        parts = s.split(":")
        try:
            nums = [float(p) for p in parts]
        except ValueError:
            return None
        sec = 0
        for n in nums:
            sec = sec * 60 + n
        return sec if sec > 0 else None
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(s|sn|sec|saniye|m|dk|min|dakika|h|sa|saat)?", s)
    if not m:
        return None
    v = float(m.group(1))
    unit = m.group(2) or "m"
    if unit in ("s", "sn", "sec", "saniye"):
        return v
    if unit in ("h", "sa", "saat"):
        return v * 3600
    return v * 60


class Ring(QAbstractButton):
    def __init__(self):
        super().__init__()
        self.setFixedSize(196, 196)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.progress = 0.0
        self.main = "00:00"
        self.sub = ""
        self.active = False

    def set(self, progress, main, sub, active):
        self.progress, self.main, self.sub, self.active = progress, main, sub, active
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(9, 9, -9, -9)
        pen = QPen(theme.ovc(36), 10)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawEllipse(r)
        if self.progress > 0:
            pen = QPen(QColor(theme.ACCENT if self.active else theme.MUTED), 10)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawArc(r, 90 * 16, -int(360 * 16 * min(1.0, self.progress)))
        p.setPen(QColor(theme.TEXT))
        size = 36 if len(self.main) <= 5 else (30 if len(self.main) <= 7 else 26)
        p.setFont(theme.ui_font(size, bold=True))
        p.drawText(r.adjusted(0, -8, 0, -8), Qt.AlignmentFlag.AlignCenter, self.main)
        p.setPen(QColor(theme.MUTED))
        p.setFont(theme.ui_font(12))
        p.drawText(QRectF(r.left(), r.center().y() + 22, r.width(), 20),
                   Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, self.sub)


class TimerPage(QWidget):
    def __init__(self, ctx, panel):
        super().__init__()
        self.ctx = ctx
        self.tm = ctx.timer
        root = QVBoxLayout(self)
        root.setContentsMargins(6, 2, 6, 0)
        root.setSpacing(6)

        top = QHBoxLayout()
        self.mode = QButtonGroup(self)
        for i, key in enumerate(("timer.countdown", "timer.stopwatch")):
            b = QPushButton(t(key))
            b.setProperty("chip", True)
            b.setCheckable(True)
            b.setChecked(i == 0)
            b.clicked.connect(lambda _=False, k=i: self._mode(k))
            self.mode.addButton(b, i)
            top.addWidget(b)
        top.addStretch(1)
        root.addLayout(top)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._countdown_view())
        self.stack.addWidget(self._stopwatch_view())
        root.addWidget(self.stack, 1)

        self.tm.changed.connect(self.refresh)
        if self.tm.sw_running and self.tm.state not in ("running", "paused"):
            self.mode.button(1).setChecked(True)
            self.stack.setCurrentIndex(1)
        self.refresh()

    # ------------------------------------------------------------ gorunumler
    def _countdown_view(self):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(22)
        self.ring = Ring()
        self.ring.clicked.connect(self.tm.toggle)
        h.addWidget(self.ring, 0, Qt.AlignmentFlag.AlignTop)

        right = QVBoxLayout()
        right.setSpacing(8)
        grid = QGridLayout()
        grid.setSpacing(6)
        for i, sec in enumerate(PRESETS):
            b = QPushButton(preset_label(sec))
            b.clicked.connect(lambda _=False, s=sec: self.tm.start(s))
            grid.addWidget(b, i // 4, i % 4)
        right.addLayout(grid)

        row = QHBoxLayout()
        self.custom = QLineEdit()
        self.custom.setPlaceholderText(t("timer.custom"))
        self.custom.returnPressed.connect(self._custom)
        row.addWidget(self.custom, 1)
        go = QPushButton(t("timer.set"))
        go.clicked.connect(self._custom)
        row.addWidget(go)
        right.addLayout(row)
        self.err = muted("", 11)
        right.addWidget(self.err)

        ctr = QHBoxLayout()
        self.start_b = QPushButton(t("timer.start"))
        self.start_b.setMinimumHeight(36)
        self.start_b.setStyleSheet(f"QPushButton{{background: {theme.ACCENT}; color: {theme.on_accent()};"
                                   f" font-weight: 600;}}")
        self.start_b.clicked.connect(self.tm.toggle)
        reset = QPushButton(t("timer.reset"))
        reset.setMinimumHeight(36)
        reset.clicked.connect(self.tm.reset)
        plus = QPushButton("+1 " + t("timer.min_short"))
        plus.setMinimumHeight(36)
        plus.clicked.connect(lambda: self.tm.add(60))
        ctr.addWidget(self.start_b, 2)
        ctr.addWidget(reset, 1)
        ctr.addWidget(plus, 1)
        right.addLayout(ctr)
        right.addStretch(1)
        h.addLayout(right, 1)
        return w

    def _stopwatch_view(self):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(22)
        self.sw_ring = Ring()
        self.sw_ring.clicked.connect(self.tm.sw_toggle)
        h.addWidget(self.sw_ring, 0, Qt.AlignmentFlag.AlignTop)
        right = QVBoxLayout()
        ctr = QHBoxLayout()
        self.sw_start = QPushButton(t("timer.start"))
        self.sw_start.setMinimumHeight(36)
        self.sw_start.setStyleSheet(f"QPushButton{{background: {theme.ACCENT}; color: {theme.on_accent()};"
                                    f" font-weight: 600;}}")
        self.sw_start.clicked.connect(self.tm.sw_toggle)
        lap = QPushButton(t("timer.lap"))
        lap.setMinimumHeight(36)
        lap.clicked.connect(self.tm.sw_lap)
        reset = QPushButton(t("timer.reset"))
        reset.setMinimumHeight(36)
        reset.clicked.connect(self.tm.sw_reset)
        ctr.addWidget(self.sw_start, 2)
        ctr.addWidget(lap, 1)
        ctr.addWidget(reset, 1)
        right.addLayout(ctr)
        self.laps = QListWidget()
        right.addWidget(self.laps, 1)
        h.addLayout(right, 1)
        return w

    # ------------------------------------------------------------
    def on_shown(self):
        self.refresh()

    def _mode(self, k):
        self.mode.button(k).setChecked(True)
        self.stack.setCurrentIndex(k)
        self.refresh()

    def _custom(self):
        sec = parse_duration(self.custom.text())
        if not sec:
            self.err.setText(t("timer.bad"))
            return
        self.err.setText("")
        self.custom.clear()
        self.tm.start(sec)

    def refresh(self):
        tm = self.tm
        st = tm.state
        sub = {"running": t("timer.of", v=fmt_clock(tm.total)), "paused": t("timer.paused"),
               "done": t("timer.done"), "idle": t("timer.ready")}[st]
        self.ring.set(tm.progress() if st != "idle" else 0, fmt_clock(tm.remaining()), sub, st == "running")
        self.start_b.setText(t("timer.pause") if st == "running" else
                             (t("timer.resume") if st == "paused" else t("timer.start")))

        el = tm.sw_elapsed()
        self.sw_ring.set((el % 60) / 60 if el else 0, fmt_clock(el, tenths=True),
                         t("timer.laps", n=len(tm.laps)) if tm.laps else "", tm.sw_running)
        self.sw_start.setText(t("timer.stop") if tm.sw_running else
                              (t("timer.resume") if el else t("timer.start")))
        if self.laps.count() != len(tm.laps):
            self.laps.clear()
            prev = 0.0
            rows = []
            for i, v in enumerate(tm.laps):
                rows.append(f"{t('timer.lap')} {i + 1}    {fmt_clock(v, True)}    +{fmt_clock(v - prev, True)}")
                prev = v
            for r in reversed(rows):
                self.laps.addItem(QListWidgetItem(r))
