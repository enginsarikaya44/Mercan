from PyQt6.QtCore import Qt, QRectF, QTimer
from PyQt6.QtGui import QPainter, QPen, QColor, QPainterPath
from PyQt6.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QGridLayout, QLabel, QPushButton, QCheckBox,
                             QSpinBox, QFrame)

from .. import theme
from ..i18n import t
from . import muted, header


class WaterRing(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(170, 170)
        self.n, self.goal = 0, 8

    def set(self, n, goal):
        self.n, self.goal = n, max(1, goal)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(10, 10, -10, -10)
        pen = QPen(theme.ovc(36), 12)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawEllipse(r)
        frac = min(1.0, self.n / self.goal)
        if frac > 0:
            pen = QPen(QColor("#4FB6FF"), 12)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawArc(r, 90 * 16, -int(360 * 16 * frac))
        # damla
        cx, cy = r.center().x(), r.center().y() - 26
        drop = QPainterPath()
        drop.moveTo(cx, cy - 13)
        drop.cubicTo(cx + 10, cy - 1, cx + 10, cy + 10, cx, cy + 10)
        drop.cubicTo(cx - 10, cy + 10, cx - 10, cy - 1, cx, cy - 13)
        p.fillPath(drop, QColor("#4FB6FF"))
        p.setPen(QColor(theme.TEXT))
        p.setFont(theme.ui_font(28, bold=True))
        p.drawText(r.adjusted(0, 14, 0, 0), Qt.AlignmentFlag.AlignCenter, f"{self.n}/{self.goal}")
        p.setPen(QColor(theme.MUTED))
        p.setFont(theme.ui_font(11))
        p.drawText(QRectF(r.left(), r.center().y() + 30, r.width(), 18), Qt.AlignmentFlag.AlignCenter,
                   t("health.glasses"))


class HealthPage(QWidget):
    def __init__(self, ctx, panel):
        super().__init__()
        self.ctx = ctx
        self.h = ctx.health
        root = QHBoxLayout(self)
        root.setContentsMargins(8, 4, 8, 0)
        root.setSpacing(22)

        left = QVBoxLayout()
        self.ring = WaterRing()
        left.addWidget(self.ring, 0, Qt.AlignmentFlag.AlignHCenter)
        row = QHBoxLayout()
        minus = QPushButton("−")
        minus.setFixedWidth(44)
        minus.clicked.connect(lambda: self.h.add_water(-1))
        plus = QPushButton(t("health.drink"))
        plus.setStyleSheet("QPushButton{background: #4FB6FF; color: #07223a; font-weight: 600;}")
        plus.clicked.connect(lambda: self.h.add_water(1))
        row.addWidget(minus)
        row.addWidget(plus, 1)
        left.addLayout(row)
        left.addStretch(1)
        root.addLayout(left)

        right = QVBoxLayout()
        right.setSpacing(6)
        right.addWidget(header(t("health.water_title")))
        self.water_on = QCheckBox(t("health.remind"))
        self.water_on.setChecked(bool(self.h.cfg["water_on"]))
        self.water_on.toggled.connect(lambda v: self.h.set("water_on", v))
        right.addWidget(self.water_on)
        g = QGridLayout()
        g.addWidget(QLabel(t("health.every")), 0, 0)
        self.water_every = self._spin(10, 240, self.h.cfg["water_every"], t("health.min"), "water_every")
        g.addWidget(self.water_every, 0, 1)
        g.addWidget(QLabel(t("health.goal")), 1, 0)
        self.goal = self._spin(1, 20, self.h.cfg["water_goal"], t("health.glass_unit"), "water_goal")
        g.addWidget(self.goal, 1, 1)
        right.addLayout(g)
        self.water_next = muted("", 11)
        right.addWidget(self.water_next)

        right.addSpacing(6)
        right.addWidget(header(t("health.break_title")))
        self.break_on = QCheckBox(t("health.remind"))
        self.break_on.setChecked(bool(self.h.cfg["break_on"]))
        self.break_on.toggled.connect(lambda v: self.h.set("break_on", v))
        right.addWidget(self.break_on)
        g2 = QGridLayout()
        g2.addWidget(QLabel(t("health.after")), 0, 0)
        self.break_every = self._spin(15, 180, self.h.cfg["break_every"], t("health.min"), "break_every")
        g2.addWidget(self.break_every, 0, 1)
        right.addLayout(g2)
        self.break_info = muted("", 11)
        right.addWidget(self.break_info)
        right.addStretch(1)
        right.addWidget(muted(t("health.quiet", a=self.h.cfg["quiet_start"], b=self.h.cfg["quiet_end"]), 10))
        root.addLayout(right, 1)

        self.h.changed.connect(self.refresh)
        self._tick = QTimer(self, interval=15_000, timeout=self.refresh)
        self.refresh()

    def _spin(self, lo, hi, val, suffix, key):
        s = QSpinBox()
        s.setMinimumHeight(30)
        s.setMinimumWidth(96)
        s.setRange(lo, hi)
        s.setValue(int(val))
        s.setSuffix(" " + suffix)
        s.setFixedWidth(110)
        s.valueChanged.connect(lambda v: self.h.set(key, v))
        return s

    def on_shown(self):
        self._tick.start()
        self.refresh()

    def hideEvent(self, e):
        self._tick.stop()
        super().hideEvent(e)

    def refresh(self):
        self.ring.set(self.h.water, self.h.cfg["water_goal"])
        if self.h.cfg["water_on"]:
            self.water_next.setText(t("health.next", m=int(self.h.next_water_in() // 60)))
        else:
            self.water_next.setText("")
        self.break_info.setText(t("health.active", m=int(self.h.active_minutes())))
