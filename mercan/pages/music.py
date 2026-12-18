import time

from PyQt6.QtCore import Qt, QRectF, QPointF, QTimer, QSize
from PyQt6.QtGui import QPixmap, QPainter, QPainterPath, QColor, QLinearGradient, QImage, QPolygonF
from PyQt6.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QLabel, QSlider, QAbstractButton)

from ..config import SETTINGS
from .. import theme, system
from ..i18n import t
from . import muted, plain_tip

COVER = 128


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
            p.setPen(QColor(255, 255, 255, 210))
            p.setFont(theme.icon_font(40))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, theme.glyph("music"))


class MediaButton(QAbstractButton):
    """Dolu, cizilmis medya ikonlari: prev / play / pause / next."""

    def __init__(self, kind, size=34):
        super().__init__()
        self.kind = kind
        self.setFixedSize(size, size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._hover = False

    def set_kind(self, kind):
        if kind != self.kind:
            self.kind = kind
            self.update()

    def enterEvent(self, e):
        self._hover = True
        self.update()

    def leaveEvent(self, e):
        self._hover = False
        self.update()

    def sizeHint(self):
        return self.size()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        if self._hover or self.isDown():
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(theme.ovc(60 if self.isDown() else 32))
            p.drawEllipse(QRectF(0, 0, w, h))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(theme.TEXT))
        cx, cy = w / 2, h / 2
        s = h * 0.42  # ikon boyu

        def tri(x0, x1, y_half):
            return QPolygonF([QPointF(x0, cy - y_half), QPointF(x1, cy), QPointF(x0, cy + y_half)])

        if self.kind == "play":
            path = QPainterPath()
            path.addPolygon(tri(cx - s * 0.38, cx + s * 0.55, s * 0.55))
            p.drawPath(path)
        elif self.kind == "pause":
            bw, bh = s * 0.3, s * 1.05
            p.drawRoundedRect(QRectF(cx - bw * 1.45, cy - bh / 2, bw, bh), bw * 0.35, bw * 0.35)
            p.drawRoundedRect(QRectF(cx + bw * 0.45, cy - bh / 2, bw, bh), bw * 0.35, bw * 0.35)
        elif self.kind in ("next", "prev"):
            sgn = 1 if self.kind == "next" else -1
            half = s * 0.42
            for off in (-s * 0.42, 0):
                x0 = cx + sgn * (off)
                x1 = cx + sgn * (off + s * 0.55)
                p.drawPolygon(tri(x0, x1, half))


class MusicPage(QWidget):
    def __init__(self, ctx, panel):
        super().__init__()
        self.ctx = ctx
        self.lyr = None
        self.pos = 0.0
        self.pos_ts = time.time()
        self.playing = False
        self.duration = 0
        root = QHBoxLayout(self)
        root.setContentsMargins(8, 6, 8, 0)
        root.setSpacing(20)

        self.cover = Cover()
        root.addWidget(self.cover, 0, Qt.AlignmentFlag.AlignTop)

        col = QVBoxLayout()
        col.setSpacing(4)

        # ust satir: baslik/sanatci  |  kontroller
        top = QHBoxLayout()
        top.setSpacing(6)
        info = QVBoxLayout()
        info.setSpacing(1)
        self.title = QLabel(t("music.nothing"))
        self.title.setFont(theme.ui_font(17, bold=True))
        self.artist = QLabel(t("music.hint"))
        self.artist.setFont(theme.ui_font(12))
        self.artist.setStyleSheet(f"color: {theme.ACCENT_2};")
        info.addWidget(self.title)
        info.addWidget(self.artist)
        top.addLayout(info, 1)
        self.prev = MediaButton("prev", 34)
        self.play = MediaButton("play", 42)
        self.next = MediaButton("next", 34)
        self.prev.clicked.connect(lambda: self._cmd("prev"))
        self.play.clicked.connect(lambda: self._cmd("toggle"))
        self.next.clicked.connect(lambda: self._cmd("next"))
        for b in (self.prev, self.play, self.next):
            top.addWidget(b, 0, Qt.AlignmentFlag.AlignVCenter)
        col.addLayout(top)

        # ses: kontrollerin altinda, kisa
        vol = QHBoxLayout()
        vol.setSpacing(6)
        self.source = muted("", 11)
        vol.addWidget(self.source, 1)
        self.mute_b = MuteButton()
        self.mute_b.clicked.connect(self._toggle_mute)
        vol.addWidget(self.mute_b)
        self.vol = QSlider(Qt.Orientation.Horizontal)
        self.vol.setRange(0, 100)
        self.vol.setFixedWidth(120)
        self.vol.valueChanged.connect(self._vol_changed)
        vol.addWidget(self.vol)
        self.vol_l = muted("", 11)
        self.vol_l.setFixedWidth(32)
        vol.addWidget(self.vol_l)
        col.addLayout(vol)
        col.addSpacing(2)

        # ilerleme
        self.seek = QSlider(Qt.Orientation.Horizontal)
        self.seek.setRange(0, 0)
        self.seek.sliderReleased.connect(self._seek)
        col.addWidget(self.seek)
        tl = QHBoxLayout()
        self.pos_l = muted("0:00", 11)
        self.dur_l = muted("", 11)
        tl.addWidget(self.pos_l)
        tl.addStretch(1)
        tl.addWidget(self.dur_l)
        col.addLayout(tl)

        # sarki sozleri
        self.line1 = QLabel("")
        self.line1.setFont(theme.ui_font(15, bold=True))
        self.line1.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.line2 = QLabel("")
        self.line2.setFont(theme.ui_font(12))
        self.line2.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.line2.setProperty("muted", True)
        for lb in (self.line1, self.line2):
            lb.setFixedHeight(22)
        col.addSpacing(2)
        col.addWidget(self.line1)
        col.addWidget(self.line2)
        col.addStretch(1)
        root.addLayout(col, 1)

        self._setting_vol = False
        self.aumid = ""
        self.app_name = ""
        self.app_vol = False
        ctx.worker.media_changed.connect(self._media)
        ctx.worker.cover_changed.connect(self.cover.set_image)
        ctx.lyrics.ready.connect(self._lyrics_ready)
        self._poll = QTimer(self, interval=2500, timeout=self._sync_volume)
        self._tick = QTimer(self, interval=1000, timeout=self._advance)
        last = getattr(ctx.worker, "last", None)
        if last:
            self._media(last)

    # ------------------------------------------------------------
    def on_shown(self):
        self._sync_volume()
        self._poll.start()
        self._retick()
        self._advance()

    def hideEvent(self, e):
        self._poll.stop()
        super().hideEvent(e)
        QTimer.singleShot(0, self._retick)

    def _retick(self):
        """Ilerleme zamanlayicisi yalnizca calarken calisir. Senkron soz varsa ve ekranda
        (panelde ya da hapta) gosteriliyorsa 200 ms, degilse 1 sn."""
        if not self.playing:
            self._tick.stop()
            return
        synced = bool(self.lyr and self.lyr.synced)
        fast = synced and (self.isVisible() or SETTINGS.data.get("pill_lyrics", True))
        self._tick.setInterval(200 if fast else 1000)
        if not self._tick.isActive():
            self._tick.start()

    def _cmd(self, name):
        if name == "toggle":
            self.playing = not self.playing
            self.play.set_kind("pause" if self.playing else "play")
            self._retick()
        self.ctx.worker.media(name)

    def _seek(self):
        self.pos = float(self.seek.value())
        self.pos_ts = time.time()
        self.ctx.worker.media("seek", self.seek.value())
        self._advance()

    def _sync_volume(self):
        """Kaydirici, calan programin kendi ses seviyesini gosterir (Windows Ses Karistiricisi).
        Programin ses oturumu bulunamazsa Windows'un genel sesine doner."""
        app = system.get_app_volume(self.aumid) if self.aumid else None
        self.app_vol = app is not None
        if app is not None:
            v, muted_ = app
        else:
            v, muted_ = system.get_volume(), system.get_mute()
        self.vol.setEnabled(v is not None)
        self.vol.setToolTip(t("music.vol_app", app=self.app_name) if self.app_vol else t("music.vol_system"))
        self.mute_b.setToolTip(self.vol.toolTip())
        if v is not None and not self.vol.isSliderDown():
            self._setting_vol = True
            self.vol.setValue(v)
            self._setting_vol = False
            self.vol_l.setText(f"{v}%")
        self.mute_b.set_muted(muted_)

    def _vol_changed(self, v):
        self.vol_l.setText(f"{v}%")
        if self._setting_vol:
            return
        if not (self.app_vol and system.set_app_volume(self.aumid, v)):
            system.set_volume(v)

    def _toggle_mute(self):
        if self.app_vol:
            cur = system.get_app_volume(self.aumid)
            if cur is not None and system.set_app_mute(self.aumid, not cur[1]):
                self._sync_volume()
                return
        system.set_mute(not system.get_mute())
        self._sync_volume()

    # ------------------------------------------------------------
    def _media(self, m):
        if not m.get("active"):
            self.title.setText(t("music.nothing"))
            self.artist.setText(t("music.hint"))
            self.source.setText("")
            if self.aumid:
                self.aumid, self.app_name = "", ""
                if self.isVisible():
                    QTimer.singleShot(0, self._sync_volume)
            self.play.set_kind("play")
            self.playing = False
            self.duration = 0
            self.seek.setRange(0, 0)
            self.pos_l.setText("0:00")
            self.dur_l.setText("")
            self.cover.set_image(b"")
            self.line1.setText("")
            self.line2.setText("")
            self.ctx.current_lyric = ""
            self._retick()
            return
        fm = self.title.fontMetrics()
        self.title.setText(fm.elidedText(m.get("title") or "—", Qt.TextElideMode.ElideRight, 330))
        self.title.setToolTip(plain_tip(m.get("title") or ""))
        afm = self.artist.fontMetrics()
        self.artist.setText(afm.elidedText(m.get("artist") or t("music.unknown_artist"),
                                           Qt.TextElideMode.ElideRight, 330))
        self.source.setText(m.get("app") or "")
        aumid = m.get("aumid") or ""
        if aumid != self.aumid:
            self.aumid, self.app_name = aumid, (m.get("app") or "")
            if self.isVisible():
                QTimer.singleShot(0, self._sync_volume)
        self.playing = bool(m.get("playing"))
        self.play.set_kind("pause" if self.playing else "play")
        self.duration = int(m.get("duration") or 0)
        if not self.seek.isSliderDown():
            self.pos = float(m.get("position") or 0)
            self.pos_ts = time.time()
        self.ctx.lyrics.request(m.get("title") or "", m.get("artist") or "", m.get("album") or "", self.duration)
        if self.ctx.lyrics.current is not None and self.lyr is not self.ctx.lyrics.current:
            self._lyrics_ready(self.ctx.lyrics.key, self.ctx.lyrics.current)
        elif self.ctx.lyrics.current is None:
            self.lyr = None
            self.line1.setText("")
            self.line2.setText("")
        self._retick()
        self._advance()

    def _lyrics_ready(self, key, lyr):
        self.lyr = lyr
        self._retick()
        if not lyr.synced:
            if lyr.instrumental:
                self.line1.setText("♪  " + t("music.instrumental"))
                self.line2.setText("")
            elif lyr.plain:
                self.line1.setText(lyr.plain[0])
                self.line2.setText(t("music.not_synced"))
            else:
                self.line1.setText("")
                self.line2.setText(t("music.no_lyrics"))
        self._advance()

    def _advance(self):
        pos = self.pos + (time.time() - self.pos_ts if self.playing else 0)
        if not self.isVisible():
            # panel kapali: yalnizca haptaki soz satirini guncelle
            lyr = self.lyr
            cur_line = ""
            if lyr and lyr.synced:
                i = lyr.index_at(pos)
                cur_line = lyr.lines[i][1] if i >= 0 else ""
            self.ctx.current_lyric = cur_line
            return
        if self.duration > 0:
            pos = min(pos, self.duration)
            self.seek.setRange(0, self.duration)
            if not self.seek.isSliderDown():
                self.seek.setValue(int(pos))
            self.pos_l.setText(fmt(pos))
            self.dur_l.setText("-" + fmt(self.duration - pos))
        lyr = self.lyr
        if lyr and lyr.synced:
            i = lyr.index_at(pos)
            cur = lyr.lines[i][1] if i >= 0 else ""
            nxt = lyr.lines[i + 1][1] if i + 1 < len(lyr.lines) else ""
            if i < 0:
                cur, nxt = "♪", lyr.lines[0][1]
            w = max(200, self.line1.width() - 8)
            self.line1.setText(self.line1.fontMetrics().elidedText(cur or "♪", Qt.TextElideMode.ElideRight, w))
            self.line2.setText(self.line2.fontMetrics().elidedText(nxt, Qt.TextElideMode.ElideRight, w))
        # hapa gonder
        cur_line = ""
        if lyr and lyr.synced:
            i = lyr.index_at(pos)
            cur_line = lyr.lines[i][1] if i >= 0 else ""
        self.ctx.current_lyric = cur_line


class MuteButton(QAbstractButton):
    def __init__(self):
        super().__init__()
        self.setFixedSize(22, 22)
        self.muted = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(t("quick.mute"))

    def set_muted(self, m):
        self.muted = m
        self.update()

    def sizeHint(self):
        return QSize(22, 22)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QColor(theme.MUTED))
        p.setFont(theme.icon_font(13))
        p.drawText(QRectF(self.rect()), Qt.AlignmentFlag.AlignCenter, theme.glyph("mute" if self.muted else "volume"))
