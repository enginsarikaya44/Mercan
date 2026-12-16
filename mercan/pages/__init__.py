from PyQt6.QtWidgets import QLabel


def build_pages(ctx, panel):
    from .music import MusicPage
    from .search import SearchPage
    from .ai import AIPage
    from .clipboard import ClipboardPage
    from .shelf import ShelfPage
    from .quick import QuickPage
    from .notes import NotesPage
    from .notifications import NotificationsPage
    from .settings import SettingsPage
    from .weather import WeatherPage
    from .system import SystemPage
    from .capture import CapturePage
    from .timer import TimerPage
    from .calendar import CalendarPage
    from .health import HealthPage
    classes = {
        "timer": TimerPage, "calendar": CalendarPage, "health": HealthPage,
        "music": MusicPage, "search": SearchPage, "ai": AIPage, "weather": WeatherPage,
        "system": SystemPage, "capture": CapturePage, "clipboard": ClipboardPage,
        "shelf": ShelfPage, "quick": QuickPage, "notes": NotesPage,
        "notifications": NotificationsPage, "settings": SettingsPage,
    }
    return {k: c(ctx, panel) for k, c in classes.items()}


def plain_tip(text):
    """Disaridan gelen metni ipucunda HTML olarak yorumlatmadan gosterir."""
    import html
    return "<qt>" + html.escape(str(text)).replace("\n", "<br>") + "</qt>" if text else ""


def plain_labels(root):
    """Paneldeki tum etiketleri duz metin yapar: sarki adi gibi dis metin HTML/resim yukleyemez."""
    from PyQt6.QtCore import Qt
    for lb in root.findChildren(QLabel):
        if not lb.property("rich"):
            lb.setTextFormat(Qt.TextFormat.PlainText)


def muted(text, px=12):
    from .. import theme
    lb = QLabel(text)
    lb.setProperty("muted", True)
    lb.setFont(theme.ui_font(px))
    lb.setWordWrap(True)
    return lb


def header(text):
    from .. import theme
    lb = QLabel(text)
    lb.setFont(theme.ui_font(13, bold=True))
    return lb
