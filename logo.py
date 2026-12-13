"""Mercan logosu: mercan-mor degrade kare, ustte ada (hap), altta iki dalga."""
from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import (QPixmap, QPainter, QPainterPath, QColor, QLinearGradient, QRadialGradient,
                         QPen, QIcon, QImage)


def paint_logo(p: QPainter, s: float, background=True):
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    if background:
        bg = QPainterPath()
        bg.addRoundedRect(QRectF(0, 0, s, s), s * 0.25, s * 0.25)
        g = QLinearGradient(0, 0, s, s)
        g.setColorAt(0.0, QColor("#FF8A5B"))
        g.setColorAt(0.5, QColor("#E2487F"))
        g.setColorAt(1.0, QColor("#5B3FD1"))
        p.fillPath(bg, g)
        glow = QRadialGradient(QPointF(s * 0.3, s * 0.2), s * 0.7)
        glow.setColorAt(0, QColor(255, 255, 255, 70))
        glow.setColorAt(1, QColor(255, 255, 255, 0))
        p.fillPath(bg, glow)

    # ada (hap)
    pill = QPainterPath()
    pw, ph = s * 0.56, s * 0.2
    pill.addRoundedRect(QRectF((s - pw) / 2, s * 0.24, pw, ph), ph / 2, ph / 2)
    p.fillPath(pill, QColor(22, 14, 34))
    # canli nokta
    r = ph * 0.22
    p.setBrush(QColor("#FF9E7A"))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QPointF((s + pw) / 2 - ph * 0.5, s * 0.24 + ph / 2), r, r)
    # kucuk ses cubuklari
    p.setBrush(QColor(255, 255, 255, 220))
    bx = (s - pw) / 2 + ph * 0.45
    for i, hh in enumerate((0.35, 0.6, 0.45)):
        h = ph * hh
        p.drawRoundedRect(QRectF(bx + i * ph * 0.22, s * 0.24 + (ph - h) / 2, ph * 0.11, h), ph * 0.05, ph * 0.05)

    # dalgalar
    pen = QPen(QColor(255, 255, 255, 235), max(1.0, s * 0.055))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setBrush(Qt.BrushStyle.NoBrush)
    for k, (y, alpha) in enumerate(((0.6, 235), (0.76, 150))):
        pen.setColor(QColor(255, 255, 255, alpha))
        p.setPen(pen)
        w = QPainterPath()
        x0, x1 = s * 0.2, s * 0.8
        yy = s * y
        amp = s * 0.05
        w.moveTo(x0, yy)
        steps = 3
        seg = (x1 - x0) / steps
        for i in range(steps):
            sx = x0 + i * seg
            w.cubicTo(sx + seg * 0.3, yy - amp, sx + seg * 0.7, yy + amp, sx + seg, yy)
        p.drawPath(w)


def logo_pixmap(size=64, background=True):
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    paint_logo(p, size, background)
    p.end()
    return pm


def logo_icon():
    ic = QIcon()
    for s in (16, 20, 24, 32, 48, 64, 128, 256):
        ic.addPixmap(logo_pixmap(s))
    return ic


def export(folder):
    """assets/mercan.png ve mercan.ico uretir (exe simgesi icin)."""
    from pathlib import Path
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    big = logo_pixmap(512).toImage()
    big.save(str(folder / "mercan.png"))
    try:
        from PIL import Image
        img = Image.open(folder / "mercan.png")
        img.save(folder / "mercan.ico", sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
    except Exception:
        logo_pixmap(256).toImage().save(str(folder / "mercan.ico"))
