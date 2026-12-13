from PyQt6.QtCore import Qt, QRectF, QTimer
from PyQt6.QtGui import QPixmap, QPainter, QPainterPath, QColor, QLinearGradient, QImage
from PyQt6.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QLabel, QToolButton, QSlider)

from .. import theme, system
from ..i18n import t
from . import muted

COVER = 150


def fmt(sec):
    sec = max(0, int(sec))
    return f"{sec // 60}:{sec % 60:02d}"


class Cover(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(COVER, COVER)
        self.img = None

    def set_image(self, data: bytes):
        img = QImage.fromData(data) if data else QImage()
        self.img = None if img.isNull() else img
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        r = QRectF(self.rect())
        path = QPainterPath()
        path.addRoundedRect(r, 16, 16)
        p.setClipPath(path)
        if self.img:
            pm = QPixmap.fromImage(self.img).scaled(
                self.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
            p.drawPixmap(int((self.width() - pm.width()) / 2), int((self.height() - pm.height()) / 2), pm)
        else:
            g = QLinearGradient(0, 0, r.width(), r.height())
            g.setColorAt(0, QColor(theme.ACCENT_2))
            g.setColorAt(1, QColor(theme.ACCENT))
            p.fillRect(r, g)
            p.setPen(QColor(255, 255, 255, 200))
            p.setFont(theme.icon_font(46))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, theme.glyph("music"))


class MusicPage(QWidget):
    def __init__(self, ctx, panel):
        super().__init__()
        self.ctx = ctx
        self.duration = 0
        root = QHBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 4)
        root.setSpacing(22)

        self.cover = Cover()
        root.addWidget(self.cover, 0, Qt.AlignmentFlag.AlignTop)

        col = QVBoxLayout()
        col.setSpacing(6)
        self.title = QLabel(t("music.nothing"))
        self.title.setFont(theme.ui_font(19, bold=True))
        self.artist = QLabel(t("music.hint"))
        self.artist.setFont(theme.ui_font(13))
        self.artist.setStyleSheet(f"color: {theme.ACCENT_2};")
        self.artist.setWordWrap(True)
        self.source = muted("", 11)
        col.addWidget(self.title)
        col.addWidget(self.artist)
        col.addWidget(self.source)
        col.addSpacing(6)

        ctr = QHBoxLayout()
        ctr.setSpacing(10)
        self.prev = self._btn("prev", 22, lambda: ctx.worker.media("prev"))
        self.play = self._btn("play", 28, lambda: ctx.worker.media("toggle"))
        self.play.setFixedSize(54, 54)
        self.play.setStyleSheet(f"QToolButton{{background: {theme.ov(40)}; border-radius: 27px;}}"
                                f"QToolButton:hover{{background: {theme.ov(70)};}}")
        self.next = self._btn("next", 22, lambda: ctx.worker.media("next"))
        ctr.addWidget(self.prev)
        ctr.addWidget(self.play)
        ctr.addWidget(self.next)
        ctr.addStretch(1)
        col.addLayout(ctr)

        self.seek = QSlider(Qt.Orientation.Horizontal)
        self.seek.setRange(0, 0)
        self.seek.sliderReleased.connect(lambda: ctx.worker.media("seek", self.seek.value()))
        col.addWidget(self.seek)
        tl = QHBoxLayout()
        self.pos_l = muted("0:00", 11)
        self.dur_l = muted("0:00", 11)
        tl.addWidget(self.pos_l)
        tl.addStretch(1)
        tl.addWidget(self.dur_l)
        col.addLayout(tl)
        col.addSpacing(4)

        vol = QHBoxLayout()
        self.mute_b = self._btn("volume", 15, self._toggle_mute)
        self.vol = QSlider(Qt.Orientation.Horizontal)
        self.vol.setRange(0, 100)
        self.vol.valueChanged.connect(self._vol_changed)
        self.vol_l = muted("", 11)
        self.vol_l.setFixedWidth(36)
        vol.addWidget(self.mute_b)
        vol.addWidget(self.vol, 1)
        vol.addWidget(self.vol_l)
        col.addLayout(vol)
        col.addStretch(1)
        root.addLayout(col, 1)

        self._setting_vol = False
        ctx.worker.media_changed.connect(self._media)
        ctx.worker.cover_changed.connect(self.cover.set_image)
        self._poll = QTimer(self, interval=2500, timeout=self._sync_volume)

    def _btn(self, g, px, fn):
        b = QToolButton()
        b.setText(theme.glyph(g))
        b.setFont(theme.icon_font(px))
        b.setFixedSize(42, 42)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.clicked.connect(fn)
        return b

    def on_shown(self):
        self._sync_volume()
        self._poll.start()

    def hideEvent(self, e):
        self._poll.stop()
        super().hideEvent(e)

    def _sync_volume(self):
        v = system.get_volume()
        self.vol.setEnabled(v is not None)
        if v is not None and not self.vol.isSliderDown():
            self._setting_vol = True
            self.vol.setValue(v)
            self._setting_vol = False
            self.vol_l.setText(f"{v}%")
        m = system.get_mute()
        self.mute_b.setText(theme.glyph("mute" if m else "volume"))

    def _vol_changed(self, v):
        self.vol_l.setText(f"{v}%")
        if not self._setting_vol:
            system.set_volume(v)

    def _toggle_mute(self):
        system.set_mute(not system.get_mute())
        self._sync_volume()

    def _media(self, m):
        if not m.get("active"):
            self.title.setText(t("music.nothing"))
            self.artist.setText(t("music.hint"))
            self.source.setText("")
            self.play.setText(theme.glyph("play"))
            self.seek.setRange(0, 0)
            self.pos_l.setText("0:00")
            self.dur_l.setText("0:00")
            self.cover.set_image(b"")
            return
        fm = self.title.fontMetrics()
        self.title.setText(fm.elidedText(m.get("title") or "—", Qt.TextElideMode.ElideRight, 440))
        self.title.setToolTip(m.get("title") or "")
        self.artist.setText(m.get("artist") or t("music.unknown_artist"))
        self.source.setText(m.get("app") or "")
        self.play.setText(theme.glyph("pause" if m.get("playing") else "play"))
        dur = int(m.get("duration") or 0)
        pos = int(m.get("position") or 0)
        if dur > 0:
            self.seek.setRange(0, dur)
            if not self.seek.isSliderDown():
                self.seek.setValue(pos)
            self.pos_l.setText(fmt(pos))
            self.dur_l.setText("-" + fmt(dur - pos))
        else:
            self.seek.setRange(0, 0)
            self.pos_l.setText("")
            self.dur_l.setText("")
