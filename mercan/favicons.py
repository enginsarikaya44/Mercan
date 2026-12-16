"""Sitelerin kendi favicon'larini indirip onbellege alir (yapay zeka sekmesi icin)."""
import threading
import urllib.request

from PyQt6.QtCore import QObject, Qt, QRectF, pyqtSignal
from PyQt6.QtGui import QPixmap, QPainter, QPainterPath, QColor, QIcon, QImage

from .config import DATA_DIR

ICON_DIR = DATA_DIR / "icons"
ICON_DIR.mkdir(exist_ok=True)

SOURCES = [
    "https://www.google.com/s2/favicons?domain={d}&sz=128",
    "https://icons.duckduckgo.com/ip3/{d}.ico",
]


def cached(domain):
    p = ICON_DIR / f"{domain}.png"
    return p if p.exists() and p.stat().st_size > 0 else None


class FaviconLoader(QObject):
    loaded = pyqtSignal(str)  # alan adi

    def __init__(self):
        super().__init__()
        self._pending = set()

    def ensure(self, domains):
        todo = [d for d in domains if not cached(d) and d not in self._pending]
        if todo:
            self._pending.update(todo)
            threading.Thread(target=self._fetch_all, args=(todo,), daemon=True).start()

    def _fetch_all(self, domains):
        for d in domains:
            for src in SOURCES:
                try:
                    req = urllib.request.Request(src.format(d=d), headers={"User-Agent": "Mozilla/5.0 Mercan"})
                    with urllib.request.urlopen(req, timeout=8) as r:  # noqa: S310
                        data = r.read(512 * 1024)
                    img = QImage.fromData(data)
                    if img.isNull() or img.width() < 24:
                        continue  # cok kucuk ya da varsayilan dunya ikonu
                    img.save(str(ICON_DIR / f"{d}.png"), "PNG")
                    self.loaded.emit(d)
                    break
                except Exception:
                    continue
            self._pending.discard(d)


def tile_icon(domain, fallback: QPixmap, size=36):
    """Beyaz yuvarlak kare icinde site logosu; yoksa yedek rozet."""
    path = cached(domain)
    if not path:
        return QIcon(fallback)
    src = QPixmap(str(path))
    if src.isNull():
        return QIcon(fallback)
    pm = QPixmap(size * 2, size * 2)
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    bg = QPainterPath()
    bg.addRoundedRect(QRectF(0, 0, size, size), size * 0.28, size * 0.28)
    p.fillPath(bg, QColor(250, 249, 253))
    inner = size * 0.66
    off = (size - inner) / 2
    p.setClipPath(bg)
    p.drawPixmap(QRectF(off, off, inner, inner), src, QRectF(src.rect()))
    p.end()
    return QIcon(pm)
