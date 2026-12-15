"""Renkler, yazi tipleri, ikon glifleri ve stil sayfasi."""
from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import QFont, QFontDatabase, QColor, QPixmap, QPainter, QPainterPath, QLinearGradient

from .config import SETTINGS

# Hazir temalar: arka plan ust/alt, hap ust/alt, vurgu, ikinci vurgu, yazi, soluk yazi, koyu mu
THEMES = {
    "mercan":   {"tr": "Mercan", "en": "Coral",
                 "bg": ((40, 30, 64), (62, 40, 82)), "pill": ((18, 14, 28), (28, 20, 42)),
                 "accent": "#8B6CFF", "accent2": "#FF8A65", "text": "#EEEAF7", "muted": "#A99FC4", "dark": True},
    "okyanus":  {"tr": "Okyanus", "en": "Ocean",
                 "bg": ((12, 34, 56), (16, 60, 86)), "pill": ((8, 18, 30), (12, 28, 44)),
                 "accent": "#33C3DB", "accent2": "#FFD166", "text": "#E8F4FA", "muted": "#94B8C9", "dark": True},
    "orman":    {"tr": "Orman", "en": "Forest",
                 "bg": ((20, 40, 32), (32, 62, 44)), "pill": ((10, 20, 16), (16, 30, 22)),
                 "accent": "#4FC57A", "accent2": "#F4D35E", "text": "#EAF5EC", "muted": "#9DBFA6", "dark": True},
    "gunbatimi": {"tr": "Gün batımı", "en": "Sunset",
                  "bg": ((70, 30, 48), (110, 50, 52)), "pill": ((30, 12, 20), (44, 18, 26)),
                  "accent": "#FF7A59", "accent2": "#FFC857", "text": "#FFF0EA", "muted": "#DDB0A6", "dark": True},
    "gece":     {"tr": "Gece", "en": "Midnight",
                 "bg": ((18, 18, 22), (28, 28, 34)), "pill": ((6, 6, 8), (14, 14, 18)),
                 "accent": "#7AA2FF", "accent2": "#FF8A65", "text": "#ECECF1", "muted": "#9A9AA8", "dark": True},
    "acik":     {"tr": "Açık", "en": "Light",
                 "bg": ((248, 246, 252), (234, 228, 246)), "pill": ((250, 249, 253), (238, 234, 248)),
                 "accent": "#6E4BFF", "accent2": "#E8613C", "text": "#1F1A2E", "muted": "#6B6385", "dark": False},
}

ACCENT = ACCENT_2 = TEXT = MUTED = ""
BG = PILL = None
DARK = True
OPACITY = 238
STYLE = ""


def ov(a):
    """Arka plan uzerine yari saydam katman (koyu temada beyaz, acik temada siyah)."""
    c = "255,255,255" if DARK else "20,10,40"
    if not DARK:
        a = int(a * 0.6)
    return f"rgba({c},{a})"


def ovc(a):
    return QColor(255, 255, 255, a) if DARK else QColor(20, 10, 40, int(a * 0.6))


def apply():
    """Ayarlardaki temayi modul degiskenlerine uygular."""
    global ACCENT, ACCENT_2, TEXT, MUTED, BG, PILL, DARK, OPACITY, STYLE
    th = THEMES.get(SETTINGS.data.get("theme", "mercan"), THEMES["mercan"])
    ACCENT = SETTINGS.data.get("accent") or th["accent"]
    ACCENT_2 = th["accent2"]
    TEXT, MUTED, DARK = th["text"], th["muted"], th["dark"]
    BG, PILL = th["bg"], th["pill"]
    OPACITY = int(SETTINGS.data.get("opacity", 94) * 255 / 100)
    STYLE = build_style()


def on_accent():
    """Vurgu rengi uzerindeki yazi rengi."""
    c = QColor(ACCENT)
    return "#111111" if (c.red() * 299 + c.green() * 587 + c.blue() * 114) / 1000 > 160 else "white"

# Segoe Fluent Icons / MDL2 kod noktalari ve yedek karakterler
GLYPHS = {
    "music": (0xE8D6, "♪"), "search": (0xE721, "⌕"), "ai": (0xE99A, "✦"),
    "clipboard": (0xE77F, "▤"), "shelf": (0xE8B7, "▭"), "quick": (0xE945, "ϟ"),
    "notes": (0xE70B, "✎"), "notifications": (0xEA8F, "◔"), "settings": (0xE713, "⚙"),
    "play": (0xE768, "▶"), "pause": (0xE769, "❚❚"), "next": (0xE893, "⏭"), "prev": (0xE892, "⏮"),
    "volume": (0xE767, "🔈"), "mute": (0xE74F, "🔇"), "brightness": (0xE706, "☀"),
    "wifi": (0xE701, "≋"), "bluetooth": (0xE702, "ᛒ"), "airplane": (0xE709, "✈"),
    "screenshot": (0xE722, "⧉"), "lock": (0xE72E, "🔒"), "taskmgr": (0xE9D9, "▦"),
    "nightlight": (0xE708, "☾"), "energy": (0xE83F, "▭"), "pin": (0xE718, "📌"),
    "pinned": (0xE840, "📌"), "delete": (0xE74D, "✕"), "copy": (0xE8C8, "⧉"),
    "add": (0xE710, "+"), "link": (0xE71B, "🔗"), "image": (0xEB9F, "▣"),
    "doc": (0xE8A5, "≡"), "folder": (0xE8B7, "▭"), "app": (0xE71D, "▦"),
    "timer": (0xE916, "⏱"), "calc": (0xE8EF, "="), "web": (0xE774, "🌐"),
    "drag": (0xE7C2, "⇲"), "system": (0xE9D2, "▲"), "capture": (0xE722, "⧉"),
    "game": (0xE7FC, "🎮"), "clear": (0xE894, "⌫"),
    "calendar": (0xE787, "▦"), "health": (0xE95E, "♥"), "convert": (0xE8AB, "⇄"),
    "translate": (0xE8C1, "文"), "swap": (0xE8AB, "⇄"), "send": (0xE724, "➤"),
}

_icon_family = None
_checked = False


def icon_family():
    global _icon_family, _checked
    if not _checked:
        _checked = True
        fams = set(QFontDatabase.families())
        for f in ("Segoe Fluent Icons", "Segoe MDL2 Assets"):
            if f in fams:
                _icon_family = f
                break
    return _icon_family


def glyph(name):
    code, fb = GLYPHS.get(name, (0, "?"))
    return chr(code) if icon_family() else fb


def icon_font(px=16):
    f = QFont(icon_family() or ui_family())
    f.setPixelSize(px)
    return f


def ui_family():
    fams = set(QFontDatabase.families())
    for f in ("Segoe UI Variable Text", "Segoe UI Variable Display", "Segoe UI", "Inter", "DejaVu Sans"):
        if f in fams:
            return f
    return QFont().family()


def ui_font(px=13, bold=False):
    f = QFont(ui_family())
    f.setPixelSize(px)
    if bold:
        f.setWeight(QFont.Weight.DemiBold)
    return f


def glyph_icon(name, color=TEXT, size=20):
    from PyQt6.QtGui import QIcon
    pm = QPixmap(size * 2, size * 2)
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QColor(color))
    p.setFont(icon_font(int(size * 0.8)))
    p.drawText(QRectF(0, 0, size, size), Qt.AlignmentFlag.AlignCenter, glyph(name))
    p.end()
    return QIcon(pm)


def letter_badge(text, color, size=40, radius=12):
    """Logo yerine renkli bas harf rozeti."""
    pm = QPixmap(size * 2, size * 2)
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    c = QColor(color)
    g = QLinearGradient(0, 0, size, size)
    g.setColorAt(0, c.lighter(125))
    g.setColorAt(1, c.darker(115))
    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, size, size), radius, radius)
    p.fillPath(path, g)
    p.setPen(QColor("white"))
    p.setFont(ui_font(int(size * 0.42), bold=True))
    p.drawText(QRectF(0, 0, size, size), Qt.AlignmentFlag.AlignCenter, text)
    p.end()
    return pm


def build_style():
    MENU_BG = "#2B2240" if DARK else "#FFFFFF"
    return f"""
QWidget {{ color: {TEXT}; }}
QLabel {{ background: transparent; }}
QLabel[muted="true"] {{ color: {MUTED}; }}
QLineEdit, QPlainTextEdit, QComboBox {{
  background: {ov(18)}; border: 1px solid {ov(26)};
  border-radius: 10px; padding: 7px 10px; color: {TEXT};
  selection-background-color: {ACCENT};
}}
QLineEdit:focus, QPlainTextEdit:focus {{ border: 1px solid {ACCENT}; }}
QComboBox QAbstractItemView {{ background: {MENU_BG}; color: {TEXT}; selection-background-color: {ACCENT}; border: none; }}
QPushButton {{
  background: {ov(20)}; border: none; border-radius: 10px;
  padding: 6px 12px; color: {TEXT};
}}
QPushButton:hover {{ background: {ov(40)}; }}
QPushButton:pressed {{ background: {ov(60)}; }}
QPushButton:checked {{ background: {ACCENT}; color: {on_accent()}; }}
QPushButton:disabled {{ color: {ov(90)}; }}
QPushButton[chip="true"] {{ padding: 4px 12px; border-radius: 12px; }}
QToolButton {{ background: transparent; border: none; border-radius: 10px; color: {TEXT}; }}
QToolButton:hover {{ background: {ov(30)}; }}
QToolButton:checked {{ background: {ov(40)}; color: {TEXT}; }}
QToolButton[tile="true"] {{ background: {ov(16)}; padding: 6px; }}
QToolButton[tile="true"]:hover {{ background: {ov(36)}; }}
QToolButton[tile="true"]:checked {{ background: {ACCENT}; color: {on_accent()}; }}
QListWidget {{ background: transparent; border: none; outline: 0; }}
QListWidget::item {{ background: {ov(14)}; border-radius: 10px; margin: 3px; padding: 6px; color: {TEXT}; }}
QListWidget::item:hover {{ background: {ov(30)}; }}
QListWidget::item:selected {{ background: {ACCENT}; color: {on_accent()}; }}
QSlider::groove:horizontal {{ height: 4px; background: {ov(45)}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: 2px; }}
QSlider::handle:horizontal {{ width: 12px; height: 12px; margin: -4px 0; border-radius: 6px; background: {'white' if DARK else ACCENT}; }}
QSpinBox {{
  background: {ov(18)}; border: 1px solid {ov(26)}; border-radius: 8px;
  padding: 2px 6px; color: {TEXT}; selection-background-color: {ACCENT};
}}
QSpinBox:focus {{ border: 1px solid {ACCENT}; }}
QSpinBox::up-button, QSpinBox::down-button {{ width: 14px; border: none; background: transparent; }}
QTextBrowser {{ background: {ov(12)}; border: 1px solid {ov(20)}; border-radius: 10px; padding: 6px; color: {TEXT}; }}
QListWidget::indicator {{ width: 14px; height: 14px; }}
QScrollBar:vertical {{ width: 6px; background: transparent; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {ov(50)}; border-radius: 3px; min-height: 24px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
QScrollBar:horizontal {{ height: 0; }}
QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 4px; background: {ov(30)}; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; }}
QMenu {{ background: {MENU_BG}; color: {TEXT}; border: 1px solid {ov(30)}; border-radius: 8px; padding: 4px; }}
QMenu::item {{ padding: 6px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: {ACCENT}; }}
QToolTip {{ background: {MENU_BG}; color: {TEXT}; border: 1px solid {ov(40)}; }}
"""


def card_style(name):
    return f"{name}{{background: {ov(16)}; border-radius: 14px;}}"


apply()
