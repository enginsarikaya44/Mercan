"""Ekran goruntusu: alan secimi, tam ekran, etkin pencere. PNG kaydeder ve panoya kopyalar."""
import ctypes
import datetime as dt
from pathlib import Path

from PyQt6.QtCore import Qt, QObject, QRect, QPoint, QTimer, pyqtSignal
from PyQt6.QtGui import QGuiApplication, QPainter, QColor, QPen, QCursor, QPixmap, QImage
from PyQt6.QtWidgets import QWidget

from . import theme
from .config import IS_WIN
from .i18n import t


def shots_dir():
    base = Path.home() / "Pictures"
    if IS_WIN:
        try:
            buf = ctypes.create_unicode_buffer(260)
            if ctypes.windll.shell32.SHGetFolderPathW(None, 0x27, None, 0, buf) == 0:  # CSIDL_MYPICTURES
                base = Path(buf.value)
        except Exception:
            pass
    d = base / "Screenshots" / "Mercan"
    d.mkdir(parents=True, exist_ok=True)
    return d


def screen_at_cursor():
    return QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()


class AreaPicker(QWidget):
    picked = pyqtSignal(QPixmap)
    cancelled = pyqtSignal()

    def __init__(self, screen, shot: QPixmap):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
                         | Qt.WindowType.WindowStaysOnTopHint)
        self.shot = shot
        self.geo = screen.geometry()
        self.scale = shot.width() / max(1, self.geo.width())
        self.origin = None
        self.sel = QRect()
        self.setGeometry(self.geo)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setMouseTracking(True)

    def start(self):
        self.show()
        self.raise_()
        self.activateWindow()
        self.setFocus()

    def paintEvent(self, _):
        p = QPainter(self)
        p.drawPixmap(self.rect(), self.shot)
        dim = QColor(10, 6, 20, 120)
        if self.sel.isNull():
            p.fillRect(self.rect(), dim)
            p.setPen(QColor("white"))
            p.setFont(theme.ui_font(15, bold=True))
            p.drawText(self.rect().adjusted(0, 40, 0, 0), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                       t("cap.overlay"))
            return
        r = self.sel.normalized()
        for part in (QRect(0, 0, self.width(), r.top()),
                     QRect(0, r.bottom() + 1, self.width(), self.height() - r.bottom()),
                     QRect(0, r.top(), r.left(), r.height()),
                     QRect(r.right() + 1, r.top(), self.width() - r.right(), r.height())):
            p.fillRect(part, dim)
        p.setPen(QPen(QColor(theme.ACCENT), 2))
        p.drawRect(r)
        label = f"{round(r.width() * self.scale)} × {round(r.height() * self.scale)}"
        p.setFont(theme.ui_font(12, bold=True))
        fm = p.fontMetrics()
        box = QRect(r.left(), max(0, r.top() - 26), fm.horizontalAdvance(label) + 16, 22)
        p.fillRect(box, QColor(20, 14, 34, 220))
        p.setPen(QColor("white"))
        p.drawText(box, Qt.AlignmentFlag.AlignCenter, label)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.RightButton:
            self._cancel()
            return
        self.origin = e.position().toPoint()
        self.sel = QRect(self.origin, self.origin)
        self.update()

    def mouseMoveEvent(self, e):
        if self.origin is not None:
            self.sel = QRect(self.origin, e.position().toPoint())
            self.update()

    def mouseReleaseEvent(self, e):
        if self.origin is None:
            return
        r = self.sel.normalized()
        self.origin = None
        if r.width() < 4 or r.height() < 4:
            self.sel = QRect()
            self.update()
            return
        s = self.scale
        crop = self.shot.copy(QRect(round(r.x() * s), round(r.y() * s), round(r.width() * s), round(r.height() * s)))
        crop.setDevicePixelRatio(1)
        self.close()
        self.picked.emit(crop)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self._cancel()

    def _cancel(self):
        self.close()
        self.cancelled.emit()


class Capturer(QObject):
    saved = pyqtSignal(str)

    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.picker = None
        self.prev_hwnd = None

    def remember_foreground(self):
        """Ada etkinlesmeden once one cikan pencereyi hatirla (etkin pencere cekimi icin)."""
        if not IS_WIN:
            return
        try:
            h = ctypes.windll.user32.GetForegroundWindow()
            if h and self.ctx.island and h != int(self.ctx.island.winId()):
                self.prev_hwnd = h
        except Exception:
            pass

    # ------------------------------------------------------------
    def _hide_then(self, fn, delay=280):
        isl = self.ctx.island
        if isl:
            isl.collapse(force=True)
            isl.hide()
        QTimer.singleShot(delay, fn)

    def _restore(self):
        game = getattr(self.ctx, "game", None)
        if self.ctx.island and not (game is not None and game.active):
            self.ctx.island.show()

    def area(self):
        self._hide_then(self._area_now)

    def _area_now(self):
        scr = screen_at_cursor()
        shot = scr.grabWindow(0)
        self.picker = AreaPicker(scr, shot)
        self.picker.picked.connect(lambda pm: (self._restore(), self._save(pm)))
        self.picker.cancelled.connect(self._restore)
        self.picker.start()

    def full(self, delay=280):
        self._hide_then(lambda: (self._save(screen_at_cursor().grabWindow(0)), self._restore()), delay)

    def delayed(self):
        self.full(3000)

    def window(self):
        self._hide_then(self._window_now)

    def _window_now(self):
        pm = None
        if IS_WIN and self.prev_hwnd:
            try:
                from ctypes import wintypes
                rect = wintypes.RECT()
                # DWMWA_EXTENDED_FRAME_BOUNDS = 9 (golgesiz gercek sinirlar, fiziksel piksel)
                ctypes.windll.dwmapi.DwmGetWindowAttribute(wintypes.HWND(self.prev_hwnd), 9,
                                                           ctypes.byref(rect), ctypes.sizeof(rect))
                from PIL import ImageGrab
                img = ImageGrab.grab(bbox=(rect.left, rect.top, rect.right, rect.bottom), all_screens=True)
                data = img.convert("RGBA").tobytes("raw", "RGBA")
                qimg = QImage(data, img.width, img.height, img.width * 4, QImage.Format.Format_RGBA8888).copy()
                pm = QPixmap.fromImage(qimg)
            except Exception:
                pm = None
        if pm is None or pm.isNull():
            pm = screen_at_cursor().grabWindow(0)
        self._save(pm)
        self._restore()

    def _save(self, pm: QPixmap):
        if pm is None or pm.isNull():
            return
        path = shots_dir() / f"Mercan_{dt.datetime.now():%Y-%m-%d_%H-%M-%S}.png"
        pm.save(str(path), "PNG")
        QGuiApplication.clipboard().setPixmap(pm)
        self.saved.emit(str(path))
        if self.ctx.island:
            QTimer.singleShot(200, lambda: self.ctx.island.peek(t("cap.saved")))

    def recent(self, n=12):
        try:
            files = sorted(shots_dir().glob("*.png"), key=lambda p: p.stat().st_mtime, reverse=True)
            return [str(f) for f in files[:n]]
        except Exception:
            return []
