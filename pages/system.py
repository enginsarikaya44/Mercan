from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import QPainter, QPainterPath, QColor, QPen, QLinearGradient
from PyQt6.QtWidgets import QWidget, QGridLayout, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton

from .. import theme, system
from ..i18n import t
from . import muted


def human(b):
    if b is None:
        return "–"
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(b) < 1024 or unit == "TB":
            return f"{b:.0f} {unit}" if unit in ("B", "KB") else f"{b:.1f} {unit}"
        b /= 1024


def speed(b):
    return human(b) + "/s" if b is not None else "–"


def duration(sec):
    sec = int(sec or 0)
    d, rem = divmod(sec, 86400)
    h, rem = divmod(rem, 3600)
    m = rem // 60
    return (f"{d}g " if d else "") + f"{h}:{m:02d}"


class Spark(QWidget):
    def __init__(self, color):
        super().__init__()
        self.color = QColor(color)
        self.values = []
        self.setMinimumHeight(46)

    def set_values(self, v):
        self.values = list(v)
        self.update()

    def paintEvent(self, _):
        if len(self.values) < 2:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        n = len(self.values)
        pts = [QPointF(i * w / (n - 1), h - 2 - (min(100, max(0, v)) / 100) * (h - 4))
               for i, v in enumerate(self.values)]
        line = QPainterPath(pts[0])
        for pt in pts[1:]:
            line.lineTo(pt)
        area = QPainterPath(line)
        area.lineTo(w, h)
        area.lineTo(0, h)
        area.closeSubpath()
        g = QLinearGradient(0, 0, 0, h)
        c1 = QColor(self.color)
        c1.setAlpha(110)
        c2 = QColor(self.color)
        c2.setAlpha(0)
        g.setColorAt(0, c1)
        g.setColorAt(1, c2)
        p.fillPath(area, g)
        p.setPen(QPen(self.color, 1.8))
        p.drawPath(line)


class Card(QFrame):
    def __init__(self, title, color):
        super().__init__()
        self.setStyleSheet(theme.card_style("Card"))
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(2)
        row = QHBoxLayout()
        lb = QLabel(title)
        lb.setFont(theme.ui_font(13, bold=True))
        row.addWidget(lb)
        row.addStretch(1)
        self.value = QLabel("–")
        self.value.setFont(theme.ui_font(20, bold=True))
        self.value.setStyleSheet(f"color: {color};")
        row.addWidget(self.value)
        lay.addLayout(row)
        self.sub = muted("", 11)
        self.sub.setWordWrap(False)
        lay.addWidget(self.sub)
        self.spark = Spark(color)
        lay.addWidget(self.spark, 1)


class SystemPage(QWidget):
    def __init__(self, ctx, panel):
        super().__init__()
        self.ctx = ctx
        self.mon = ctx.sysmon
        root = QVBoxLayout(self)
        root.setContentsMargins(4, 2, 4, 0)
        grid = QGridLayout()
        grid.setSpacing(10)
        self.cpu = Card(t("sys.cpu"), theme.ACCENT)
        self.gpu = Card(t("sys.gpu"), "#4EDCE6")
        self.ram = Card(t("sys.ram"), theme.ACCENT_2)
        grid.addWidget(self.cpu, 0, 0)
        grid.addWidget(self.gpu, 0, 1)
        grid.addWidget(self.ram, 1, 0)

        other = QFrame()
        other.setObjectName("other")
        other.setStyleSheet(theme.card_style("#other"))
        ol = QVBoxLayout(other)
        ol.setContentsMargins(14, 10, 14, 10)
        ol.setSpacing(4)
        h = QHBoxLayout()
        dl = QLabel(t("sys.disk"))
        dl.setFont(theme.ui_font(13, bold=True))
        h.addWidget(dl)
        h.addStretch(1)
        self.disk_v = QLabel("–")
        self.disk_v.setFont(theme.ui_font(13, bold=True))
        h.addWidget(self.disk_v)
        ol.addLayout(h)
        self.disk_bar = Bar()
        ol.addWidget(self.disk_bar)
        self.net = muted("", 12)
        ol.addWidget(self.net)
        self.uptime = muted("", 11)
        ol.addWidget(self.uptime)
        ol.addStretch(1)
        tm = QPushButton(t("sys.taskmgr"))
        tm.clicked.connect(lambda: system.open_target("taskmgr.exe"))
        ol.addWidget(tm, 0, Qt.AlignmentFlag.AlignRight)
        grid.addWidget(other, 1, 1)
        root.addLayout(grid, 1)
        self.mon.sampled.connect(self._update)

    def on_shown(self):
        self.mon.detailed = True
        if self.mon.last:
            self._update(self.mon.last)

    def hideEvent(self, e):
        self.mon.detailed = False
        super().hideEvent(e)

    def _update(self, d):
        if not self.isVisible():
            return
        m = self.mon
        if d.get("cpu") is not None:
            self.cpu.value.setText(f"{d['cpu']:.0f}%")
        self.cpu.sub.setText(self._elide(self.cpu.sub, m.cpu_name))
        self.cpu.spark.set_values(m.hist["cpu"])
        if d.get("gpu") is not None:
            self.gpu.value.setText(f"{d['gpu']:.0f}%")
            extra = []
            if d.get("gpu_temp") is not None:
                extra.append(f"{d['gpu_temp']:.0f}°C")
            if d.get("vram_used"):
                extra.append("VRAM " + human(d["vram_used"]) +
                             (f" / {human(d['vram_total'])}" if d.get("vram_total") else ""))
            name = m.gpu_name or ""
            self.gpu.sub.setText(self._elide(self.gpu.sub, "  ·  ".join([x for x in [name] + extra if x])))
            self.gpu.spark.set_values(m.hist["gpu"])
        else:
            self.gpu.value.setText("–")
            self.gpu.sub.setText(t("sys.gpu_na"))
        if d.get("ram") is not None:
            self.ram.value.setText(f"{d['ram']:.0f}%")
            self.ram.sub.setText(f"{human(d['ram_used'])} / {human(d['ram_total'])}")
            self.ram.spark.set_values(m.hist["ram"])
        if d.get("disk") is not None:
            self.disk_v.setText(f"{human(d['disk_used'])} / {human(d['disk_total'])}")
            self.disk_bar.set(d["disk"])
        self.net.setText(f"{t('sys.net')}:  ↓ {speed(d.get('down'))}    ↑ {speed(d.get('up'))}")
        if d.get("uptime"):
            self.uptime.setText(t("sys.uptime", v=duration(d["uptime"])))

    def _elide(self, label, text):
        return label.fontMetrics().elidedText(text or "", Qt.TextElideMode.ElideRight, 290)


class Bar(QWidget):
    def __init__(self):
        super().__init__()
        self.v = 0
        self.setFixedHeight(10)

    def set(self, v):
        self.v = v
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(theme.ovc(40))
        p.drawRoundedRect(r, 5, 5)
        fill = QRectF(r.x(), r.y(), r.width() * min(100, self.v) / 100, r.height())
        p.setBrush(QColor("#FF5D73" if self.v > 90 else theme.ACCENT))
        p.drawRoundedRect(fill, 5, 5)
