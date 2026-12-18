"""Ana pencere: ekranin ustunde hap, uzerine gelince panele donusur."""
import datetime as dt

from PyQt6.QtCore import (Qt, QRect, QRectF, QPropertyAnimation, QEasingCurve, QTimer)
from PyQt6.QtGui import (QPainter, QPainterPath, QColor, QLinearGradient, QPen, QGuiApplication,
                         QCursor, QFontMetrics)
from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QStackedWidget,
                             QToolButton, QButtonGroup, QLineEdit, QLabel, QPlainTextEdit, QTextEdit)

from . import theme
from .config import SETTINGS
from .i18n import t, lang, set_lang, clock, short_date, long_date
from .weather import describe, fmt_temp, draw_weather

BASE_PILL_W, BASE_PILL_H, BASE_PEEK_W = 340, 36, 440
TUCK_W, TUCK_H = 150, 9   # "ince cizgi" stili: ustte kalan tutamac
NOTCH_W, NOTCH_H = 190, 30  # "centik" stili (hap boyutuyla olceklenir)
EAR = 9                     # centigin ekran kenarina kivrilan omuzlari


def _panel_factor():
    from . import config
    return config.APPLIED_PANEL_SCALE or 1.0


def pill_scale():
    """Hap olcegi. Panel olcegi tum uygulamayi buyuttugu icin hap bundan bagimsiz kalsin diye bolunur."""
    return max(0.7, min(1.6, SETTINGS.data.get("pill_scale", 100) / 100)) / _panel_factor()


def notch_scale():
    return max(0.7, min(1.6, SETTINGS.data.get("notch_scale", 100) / 100)) / _panel_factor()


def width_scale():
    return max(0.7, min(1.6, SETTINGS.data.get("pill_width", 100) / 100))


def clock_scale():
    return max(0.8, min(1.6, SETTINGS.data.get("clock_scale", 100) / 100))


def pw():
    return round(BASE_PILL_W * pill_scale() * width_scale())


def ph():
    return round(BASE_PILL_H * pill_scale())


def peekw():
    return round(BASE_PEEK_W * pill_scale() * width_scale())
PANEL_W = 700
# Sekmeye gore panel yuksekligi: icerik kadar, bos alan kalmasin
TAB_H = {"calendar": 340, "health": 300, "timer": 292, "music": 262, "search": 360, "ai": 290, "weather": 320, "system": 380, "capture": 340,
         "clipboard": 380, "shelf": 330, "quick": 320, "notes": 340, "notifications": 350, "settings": 560}


def panel_h(tab, page=None):
    if page is not None and hasattr(page, "preferred_height"):
        return page.preferred_height()
    return TAB_H.get(tab, 360)
TOP_GAP = 6

TABS = ["music", "search", "ai", "weather", "calendar", "timer", "health", "system", "capture", "clipboard",
        "shelf", "quick", "notes", "notifications", "settings"]


def tab_order():
    """Ayarlardaki siraya gore tum sekmeler (yeni eklenenler sona)."""
    saved = [k for k in SETTINGS.data.get("tabs_order", []) if k in TABS]
    order = saved + [k for k in TABS if k not in saved]
    order.remove("settings")
    return order + ["settings"]


def visible_tabs():
    hidden = set(SETTINGS.data.get("tabs_hidden", [])) - {"settings"}
    return [k for k in tab_order() if k not in hidden]


def island_shape():
    """'notch': ust kenara yapisik, alt koseleri yuvarlak ada (varsayilan) | 'float': yuzen hap"""
    return SETTINGS.data.get("island_shape", "notch")


def tuck_notch():
    """Gizlenince centik/ada cizilir mi (ince cizgi degil)."""
    return bool(SETTINGS.data.get("auto_hide", False)) and hide_style() in ("notch", "pill")


def flush_style():
    """Ada ekranin ust kenarina yapisik cizilir mi."""
    return island_shape() == "notch" or tuck_notch()


def _bg_path(rect: QRectF, radius):
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)
    return path


def _notch_path(rect: QRectF, radius, ear=EAR):
    """Ust kenari duz, alt kosesi yuvarlak; yanlarda ekran kenarina kivrilan omuzlar."""
    x0, y0, x1, y1 = rect.left(), rect.top(), rect.right(), rect.bottom()
    h = y1 - y0
    ear = min(ear, h / 2)
    radius = max(0.0, min(radius, h - ear, (x1 - x0 - 2 * ear) / 2))
    p = QPainterPath()
    p.moveTo(x0, y0)
    p.quadTo(x0 + ear, y0, x0 + ear, y0 + ear)
    p.lineTo(x0 + ear, y1 - radius)
    p.quadTo(x0 + ear, y1, x0 + ear + radius, y1)
    p.lineTo(x1 - ear - radius, y1)
    p.quadTo(x1 - ear, y1, x1 - ear, y1 - radius)
    p.lineTo(x1 - ear, y0 + ear)
    p.quadTo(x1 - ear, y0, x1, y0)
    p.closeSubpath()
    return p


def monitor_mode():
    """'primary' | 'follow' | ekran kimligi"""
    return SETTINGS.data.get("monitor", "primary") or "primary"


def screen_id(scr):
    """Ekranin kalici kimligi: Windows aygit adi (\\\\.\\DISPLAY2) + model."""
    return f"{scr.name()}|{scr.model() or scr.manufacturer()}"


def screen_label(scr, idx):
    g = scr.geometry()
    dpr = scr.devicePixelRatio()
    w, h = round(g.width() * dpr), round(g.height() * dpr)
    name = (scr.model() or scr.manufacturer() or scr.name()).strip() or scr.name()
    prim = " ★" if scr is QGuiApplication.primaryScreen() else ""
    return f"{idx}. {name} · {w}×{h}{prim}"


def hide_style():
    return SETTINGS.data.get("hide_style", "notch")


def notch_size():
    sc = notch_scale()
    return round(NOTCH_W * sc) + 2 * EAR, round(NOTCH_H * sc)


# ====================================================================== hap
class PillView(QWidget):
    def __init__(self, ctx, parent):
        super().__init__(parent)
        self.ctx = ctx
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.title = ""
        self.playing = False
        self.peek = None
        self.weather = None  # (tur, gunduz, sicaklik_metni)
        self._phase = 0
        self._clock = QTimer(self, interval=1000, timeout=self._clock_tick)
        self._shown_key = None
        self._clock.start()
        self._bars = QTimer(self, interval=110, timeout=self._step)
        ctx.worker.media_changed.connect(self._media)
        ctx.weather.updated.connect(self._weather)

    def _media(self, m):
        self.title = (m.get("title") or "") if m.get("active") else ""
        if m.get("active") and m.get("artist"):
            self.title += "  ·  " + m["artist"]
        self.playing = bool(m.get("active") and m.get("playing"))
        if self.playing and not self._bars.isActive():
            self._bars.start()
        elif not self.playing:
            self._bars.stop()
        self.update()
        isl = self.parentWidget()
        if isl is not None and getattr(isl, "tucked", False):
            isl.update()
            if self.playing and hasattr(isl, "_notch_t") and isl.isVisible():
                isl._notch_t.start(150)

    def _weather(self, d):
        cur = d.get("current", {})
        kind, _ = describe(cur.get("weather_code", 3))
        self.weather = (kind, bool(cur.get("is_day", 1)), fmt_temp(cur.get("temperature_2m")))
        self.update()

    def _step(self):
        self._phase += 1
        self.update()

    def _clock_tick(self):
        """Saniyede bir yalnizca gosterilen bir sey degistiyse yeniden ciz (saat dakikada bir degisir)."""
        if not self.isVisible():
            return
        tt = self.ctx.timer.pill_text() if getattr(self.ctx, "timer", None) else ""
        key = (dt.datetime.now().strftime("%Y%m%d%H%M"), tt, getattr(self.ctx, "current_lyric", ""))
        if key != self._shown_key:
            self._shown_key = key
            self.update()

    def set_peek(self, text):
        self.peek = text
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        now = dt.datetime.now()
        sc = pill_scale()
        p.scale(sc, sc)
        base = QRectF(0, 0, self.width() / sc, self.height() / sc).toRect()
        ear = EAR / sc if flush_style() else 0
        r = base.adjusted(int(16 + ear), 0, int(-14 - ear), 0)
        cy = r.center().y()

        # sol: saat (AM/PM)
        p.setFont(theme.ui_font(round(14 * clock_scale()), bold=True))
        p.setPen(QColor(theme.TEXT))
        ck = clock(now)
        cw = QFontMetrics(p.font()).horizontalAdvance(ck)
        p.drawText(QRect(r.left(), r.top(), cw, r.height()), Qt.AlignmentFlag.AlignVCenter, ck)
        left = r.left() + cw + 12

        # sag: zamanlayici + hava + muzik cubuklari
        right = r.right()
        tt = self.ctx.timer.pill_text() if getattr(self.ctx, "timer", None) else ""
        if self.weather:
            p.setFont(theme.ui_font(12, bold=True))
            tw = QFontMetrics(p.font()).horizontalAdvance(self.weather[2])
            p.setPen(QColor(theme.TEXT))
            p.drawText(QRect(right - tw, r.top(), tw, r.height()), Qt.AlignmentFlag.AlignVCenter, self.weather[2])
            draw_weather(p, QRectF(right - tw - 22, cy - 10, 20, 20), self.weather[0], self.weather[1])
            right -= tw + 30
        if tt:
            p.setFont(theme.ui_font(12, bold=True))
            tw = QFontMetrics(p.font()).horizontalAdvance(tt)
            box = QRectF(right - tw - 16, cy - 11, tw + 16, 22)
            pp = QPainterPath()
            pp.addRoundedRect(box, 11, 11)
            p.fillPath(pp, QColor(theme.ACCENT))
            p.setPen(QColor(theme.on_accent()))
            p.drawText(box, Qt.AlignmentFlag.AlignCenter, tt)
            right -= tw + 24
        if self.playing:
            bx = right - 14
            for i in range(4):
                h = 5 + ((self._phase * (i + 2) * 7 + i * 13) % 11)
                p.fillRect(QRectF(bx + i * 4, cy - h / 2, 2.5, h), QColor(theme.ACCENT_2))
            right = bx - 10

        # orta: bildirim > sarki > gun ve tarih
        if self.peek:
            text, col, bold = self.peek, theme.ACCENT_2, True
        elif self.playing and SETTINGS.data.get("pill_lyrics", True) and getattr(self.ctx, "current_lyric", ""):
            text, col, bold = self.ctx.current_lyric, theme.TEXT, False
        elif self.title and self.playing:
            text, col, bold = self.title, theme.MUTED, False
        else:
            text, col, bold = short_date(now), theme.MUTED, False
        p.setFont(theme.ui_font(12, bold=bold))
        p.setPen(QColor(col))
        box = QRect(left, r.top(), right - left, r.height())
        el = QFontMetrics(p.font()).elidedText(text, Qt.TextElideMode.ElideRight, box.width())
        p.drawText(box, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignHCenter, el)


# ====================================================================== panel
class PanelView(QWidget):
    def __init__(self, ctx, island):
        super().__init__(island)
        self.ctx = ctx
        self.island = island
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 10, 16, 14)
        lay.setSpacing(8)

        bar = QHBoxLayout()
        bar.setSpacing(2)
        bar.addStretch(1)
        self.group = QButtonGroup(self)
        self.buttons = {}
        self.date = QLabel(self)
        self.date.setFont(theme.ui_font(11))
        self.date.setStyleSheet(f"color: {theme.MUTED};")
        self.date.setFixedWidth(118)
        self._date_t = QTimer(self, interval=30_000, timeout=self._update_date)
        self._date_t.start()
        self._update_date()
        bar.insertWidget(0, self.date)
        shown = visible_tabs()
        for key in tab_order():
            b = QToolButton(self)
            if key == "weather":
                from .weather import weather_icon
                b.setIcon(weather_icon("partly", True, 18))
            else:
                b.setText(theme.glyph(key))
            b.setFont(theme.icon_font(15))
            b.setToolTip(t("tab." + key))
            b.setCheckable(True)
            b.setFixedSize(30, 30)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self.show_tab(k))
            self.group.addButton(b)
            self.buttons[key] = b
            b.setVisible(key in shown)
            bar.addWidget(b)
        bar.addStretch(1)
        self.lang_b = QToolButton(self)
        self.lang_b.setText("EN" if lang() == "tr" else "TR")
        self.lang_b.setFont(theme.ui_font(11, bold=True))
        self.lang_b.setToolTip(t("lang.toggle"))
        self.lang_b.setFixedSize(34, 30)
        self.lang_b.clicked.connect(lambda: island.switch_language("en" if lang() == "tr" else "tr"))
        bar.addWidget(self.lang_b)
        self.pin = QToolButton(self)
        self.pin.setText(theme.glyph("pin"))
        self.pin.setFont(theme.icon_font(13))
        self.pin.setToolTip(t("pin"))
        self.pin.setCheckable(True)
        self.pin.setFixedSize(30, 30)
        self.pin.setChecked(island.pinned)
        self.pin.toggled.connect(lambda v: setattr(island, "pinned", v))
        bar.addWidget(self.pin)
        lay.addLayout(bar)

        self.stack = QStackedWidget(self)
        lay.addWidget(self.stack, 1)
        from .pages import build_pages
        self.pages = build_pages(ctx, self)
        from .pages import plain_labels
        for key in TABS:
            self.stack.addWidget(self.pages[key])
            plain_labels(self.pages[key])
        self.current = None
        last = SETTINGS.data.get("last_tab")
        self.show_tab(last if last in shown else shown[0])

    def _update_date(self):
        self.date.setText(short_date(dt.datetime.now()))
        self.date.setToolTip(long_date(dt.datetime.now()))

    def show_tab(self, key):
        self.current = key
        self.buttons[key].setChecked(True)
        page = self.pages[key]
        self.stack.setCurrentWidget(page)
        if key not in ("search", "settings"):
            SETTINGS.data["last_tab"] = key
            SETTINGS.save()
        if self.isVisible() and hasattr(page, "on_shown"):
            page.on_shown()
        self.island.fit_tab()

    def on_shown(self):
        page = self.pages[self.current]
        if hasattr(page, "on_shown"):
            page.on_shown()


# ====================================================================== ada
class Island(QWidget):
    def __init__(self, ctx):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
                         | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.NoDropShadowWindowHint)
        self.ctx = ctx
        ctx.island = self
        self.setWindowTitle("Mercan")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAcceptDrops(True)
        self.expanded = False
        self.pinned = False
        self._peeking = False
        self.tucked = False

        self.pill = PillView(ctx, self)
        self.panel = PanelView(ctx, self)
        self.panel.setStyleSheet(theme.STYLE)
        self.panel.hide()

        self.anim = QPropertyAnimation(self, b"geometry", self)
        self.anim.setDuration(240)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.anim.finished.connect(self._anim_done)

        self._expand_t = QTimer(self, singleShot=True, timeout=self.expand)
        self._collapse_t = QTimer(self, singleShot=True, timeout=self.collapse)
        self._peek_t = QTimer(self, singleShot=True, timeout=self._end_peek)
        self._tuck_t = QTimer(self, singleShot=True, timeout=self.tuck)
        self._notch_t = QTimer(self, interval=150, timeout=self._notch_tick)

        # coklu monitor: ada hangi ekranda duracak
        self._screen = None
        self._watched = set()
        self._follow_t = QTimer(self, interval=350, timeout=self._follow_tick)
        app = QGuiApplication.instance()
        app.screenAdded.connect(lambda *_: QTimer.singleShot(300, self.apply_monitor))
        app.screenRemoved.connect(lambda *_: QTimer.singleShot(300, self.apply_monitor))
        app.primaryScreenChanged.connect(lambda *_: QTimer.singleShot(300, self.apply_monitor))
        self._screen = self.target_screen()
        self._watch_screens()
        self.setGeometry(self._rect(pw(), ph()))
        if monitor_mode() == "follow":
            self._follow_t.start()
        ctx.notes_center.notified.connect(lambda ti, bo: self.peek(f"{ti}: {bo}" if bo else ti))
        QTimer.singleShot(3000, self.schedule_tuck)

    # ------------------------------------------------------------ monitor
    def target_screen(self):
        """Ayara gore adanin duracagi ekran. Secilen ekran takili degilse ana ekran."""
        mode = monitor_mode()
        screens = QGuiApplication.screens()
        if mode == "follow":
            s = QGuiApplication.screenAt(QCursor.pos())
            if s:
                return s
        elif mode != "primary":
            for s in screens:
                if screen_id(s) == mode:
                    return s
        return QGuiApplication.primaryScreen()

    def screen_geo(self):
        scr = self._screen
        if scr is None or scr not in QGuiApplication.screens():
            scr = self._screen = self.target_screen()
        return scr.geometry() if scr else QRect(0, 0, 1920, 1080)

    def _watch_screens(self):
        for s in QGuiApplication.screens():
            if id(s) not in self._watched:
                self._watched.add(id(s))
                s.geometryChanged.connect(lambda *_, sc=s: self._screen_geo_changed(sc))

    def _screen_geo_changed(self, scr):
        if scr is self._screen:
            self.anim.stop()
            self.setGeometry(self._current_rect())

    def apply_monitor(self):
        """Ayar degisti ya da ekran takildi/cikarildi: adayi dogru ekrana tasi."""
        self._watch_screens()
        if monitor_mode() == "follow":
            self._follow_t.start()
        else:
            self._follow_t.stop()
        self.move_to_screen(self.target_screen(), force=True)

    def move_to_screen(self, scr, force=False):
        if scr is None or (scr is self._screen and not force):
            return
        self._screen = scr
        self.anim.stop()
        self.setGeometry(self._current_rect())
        self.update()

    def _follow_tick(self):
        """Fare baska ekrana gecince ada da gecer (panel acikken ya da ustundeyken beklemez)."""
        if self.expanded or self.pinned or self.anim.state() == self.anim.State.Running:
            return
        if self.geometry().contains(QCursor.pos()):
            return
        s = QGuiApplication.screenAt(QCursor.pos())
        if s is not None and s is not self._screen:
            self.move_to_screen(s)

    def _to_cursor_screen(self):
        """Kisayolla acilista takip modunda farenin oldugu ekranda ac."""
        if monitor_mode() == "follow" and not self.expanded:
            s = QGuiApplication.screenAt(QCursor.pos())
            if s is not None and s is not self._screen:
                self._screen = s
                self.anim.stop()
                self.setGeometry(self._current_rect())

    # ------------------------------------------------------------ geometri
    def _rect(self, w, h):
        g = self.screen_geo()
        # centik seklinde ya da gizlenirken ekranin ust kenarina yapisik
        gap = 0 if (SETTINGS.data.get("auto_hide", False) or island_shape() == "notch") else TOP_GAP
        return QRect(g.x() + (g.width() - w) // 2, g.y() + gap, w, h)

    def _tuck_rect(self):
        g = self.screen_geo()
        if hide_style() in ("notch", "pill"):
            w, h = notch_size()
        else:
            w, h = TUCK_W, TUCK_H
        return QRect(g.x() + (g.width() - w) // 2, g.y(), w, h)

    def _current_rect(self):
        if self.tucked:
            return self._tuck_rect()
        if self.expanded:
            return self._rect(PANEL_W, panel_h(self.panel.current, self.panel.pages.get(self.panel.current)))
        return self._rect(peekw() if self._peeking else pw(), ph())

    def _animate(self, target):
        self.anim.stop()
        self.anim.setStartValue(self.geometry())
        self.anim.setEndValue(target)
        self.anim.start()

    def resizeEvent(self, e):
        self.pill.setGeometry(self.rect())
        self.panel.setGeometry(0, 0, PANEL_W, max(self.height(), 200) if self.expanded else panel_h(self.panel.current, self.panel.pages.get(self.panel.current)))
        super().resizeEvent(e)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        flush = flush_style()
        if self.tucked and tuck_notch():
            self._paint_notch(p, r)
            return
        if self.tucked and self.height() <= TUCK_H + 1:
            bar = QRectF(r.center().x() - 36, 2, 72, 5)
            path = _bg_path(bar, 2.5)
            c = QColor(*theme.PILL[1], 230)
            p.fillPath(path, c)
            p.setPen(QPen(theme.ovc(70), 1))
            p.drawPath(path)
            return
        radius = min(r.height() / 2, 24)
        g = QLinearGradient(0, 0, 0, r.height())
        top, bottom = theme.PILL if r.height() <= ph() + 1 else theme.BG
        alpha = max(theme.OPACITY, 235) if r.height() <= ph() + 1 else theme.OPACITY
        g.setColorAt(0, QColor(*top, alpha))
        g.setColorAt(1, QColor(*bottom, alpha))
        if flush:
            # centikten buyuyormus gibi: ust kenar ekrana yapisik ve duz
            path = _notch_path(QRectF(self.rect()), radius)
            p.fillPath(path, g)
            return
        path = _bg_path(r, radius)
        p.fillPath(path, g)
        p.setPen(QPen(theme.ovc(40), 1))
        p.drawPath(path)

    def _paint_notch(self, p, r):
        """Gizli durum: siyah centik, icinde kucuk saat / muzik / zamanlayici."""
        rect = QRectF(self.rect())
        mini = hide_style() == "pill"   # "ada": tema renginde, kenardan ayri yuzen kucuk hap
        if mini:
            cap = QRectF(EAR + 2, 3, rect.width() - 2 * EAR - 4, rect.height() - 5)
            path = QPainterPath()
            path.addRoundedRect(cap, cap.height() / 2, cap.height() / 2)
            g = QLinearGradient(0, cap.top(), 0, cap.bottom())
            g.setColorAt(0, QColor(*theme.PILL[0], max(theme.OPACITY, 235)))
            g.setColorAt(1, QColor(*theme.PILL[1], max(theme.OPACITY, 235)))
            p.fillPath(path, g)
            edge = QColor(theme.ACCENT)
            edge.setAlpha(150)
            p.setPen(QPen(edge, 1.2))
            p.drawPath(path)
        else:
            path = _notch_path(rect, min(rect.height() * 0.45, 14))
            p.fillPath(path, QColor(0, 0, 0))
        nw, nh = notch_size()
        if self.width() > nw + 40 or self.height() > nh + 6:
            if self.anim.state() != self.anim.State.Running:
                # animasyon yokken boyut takili kalmis: centik boyutuna oturt
                QTimer.singleShot(0, lambda: self._settle(tucked=True) if self.tucked else None)
            return  # animasyon suruyor, icerigi sonra ciz
        sc = notch_scale()
        body = QRectF(EAR + 10 * sc, 3 if mini else 0, rect.width() - 2 * EAR - 20 * sc, rect.height() - (5 if mini else 2))
        cy = body.center().y()
        tt = self.ctx.timer.pill_text() if getattr(self.ctx, "timer", None) else ""
        playing = self.pill.playing
        p.setFont(theme.ui_font(max(10, round(13 * sc * clock_scale())), bold=True))
        if tt:
            p.setPen(QColor(theme.ACCENT))
            p.drawText(body, Qt.AlignmentFlag.AlignCenter, "⏱ " + tt)
            return
        p.setPen(QColor(theme.TEXT) if mini else QColor(235, 235, 240))
        ck = clock(dt.datetime.now())
        if playing:
            p.drawText(body, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, ck)
            ph_ = self.pill._phase
            bx = body.right() - 16 * sc
            for i in range(4):
                h = (4 + ((ph_ * (i + 2) * 7 + i * 13) % 9)) * sc
                p.fillRect(QRectF(bx + i * 4 * sc, cy - h / 2, 2.2 * sc, h), QColor(theme.ACCENT_2))
        else:
            p.drawText(body, Qt.AlignmentFlag.AlignCenter, ck)

    # ------------------------------------------------------------ ac / kapa
    def expand(self, tab=None):
        if tab:
            self.panel.show_tab(tab)
        if self.expanded:
            return
        self._tuck_t.stop()
        if self.tucked:
            self.tucked = False
        self.expanded = True
        self._peek_t.stop()
        self._peeking = False
        self.pill.set_peek(None)
        self.pill.hide()
        self._animate(self._rect(PANEL_W, panel_h(self.panel.current, self.panel.pages.get(self.panel.current))))

    def collapse(self, force=False):
        if not self.expanded:
            return
        if not force:
            if self.pinned or QApplication.activePopupWidget() is not None:
                return
            if self.geometry().contains(QCursor.pos()):
                return
            if self._typing():
                return
        self.expanded = False
        self.panel.hide()
        self.pill.show()
        self._animate(self._rect(pw(), ph()))

    def _typing(self):
        fw = QApplication.focusWidget()
        return self.isActiveWindow() and isinstance(fw, (QLineEdit, QPlainTextEdit, QTextEdit)) \
            and bool(fw.text() if isinstance(fw, QLineEdit) else fw.toPlainText())

    def _anim_done(self):
        if self.expanded and not self.panel.isVisible():
            self.panel.show()
            self.panel.on_shown()
        game = getattr(self.ctx, "game", None)
        if not self.expanded and game is not None and game.active and not self._peeking:
            self.hide()
        elif not self.expanded and not self.tucked and not self._peeking:
            self.schedule_tuck()
        self.update()

    # ------------------------------------------------------------ otomatik gizle
    def auto_hide_on(self):
        return bool(SETTINGS.data.get("auto_hide", False))

    def schedule_tuck(self, ms=None):
        if not self.auto_hide_on() or self.expanded or self.pinned or self._peeking:
            return
        self._tuck_t.start(ms if ms is not None else int(SETTINGS.data.get("auto_hide_delay", 1500)))

    def _notch_tick(self):
        if not (self.tucked and self.isVisible()):
            self._notch_t.stop()
            return
        # muzik caliyorsa cubuklar oynar (150 ms); degilse saniyede bir, yalnizca saat/sayac degisince
        if self.pill.playing:
            self._notch_t.setInterval(150)
            self.update()
            return
        self._notch_t.setInterval(1000)
        tt = self.ctx.timer.pill_text() if getattr(self.ctx, "timer", None) else ""
        key = (dt.datetime.now().strftime("%Y%m%d%H%M"), tt)
        if key != getattr(self, "_notch_key", None):
            self._notch_key = key
            self.update()

    def tuck(self):
        if (not self.auto_hide_on() or self.expanded or self.pinned or self._peeking or self.tucked
                or self.geometry().contains(QCursor.pos())):
            return
        self.tucked = True
        self.pill.hide()
        self._animate(self._tuck_rect())
        if hide_style() in ("notch", "pill"):
            self._notch_t.start()

    def untuck(self):
        self._tuck_t.stop()
        if not self.tucked:
            return
        self.tucked = False
        self.pill.show()
        self._animate(self._rect(pw(), ph()))

    def apply_pill_settings(self):
        """Boyut ya da otomatik gizle degisince cagrilir."""
        if self.expanded:
            return
        if not self.auto_hide_on() and self.tucked:
            self.untuck()
            return
        if self.tucked:
            self._animate(self._tuck_rect())
            if hide_style() in ("notch", "pill"):
                self._notch_t.start()
            self.update()
            return
        if not self.tucked:
            self._animate(self._rect(peekw() if self._peeking else pw(), ph()))
        self.pill.update()
        self.schedule_tuck(1200)

    def fit_tab(self):
        """Acikken sekme degisince yuksekligi icerige uydur."""
        if self.expanded and getattr(self, "panel", None) is not None:
            target = self._rect(PANEL_W, panel_h(self.panel.current, self.panel.pages.get(self.panel.current)))
            if target != self.geometry() and (self.anim.state() != self.anim.State.Running
                                              or self.anim.endValue() != target):
                self._animate(target)

    def apply_theme(self):
        theme.apply()
        self.rebuild_panel()
        self.pill.update()
        self.update()
        for cb in self.ctx.on_language:
            cb()

    def switch_language(self, code):
        set_lang(code)
        self.rebuild_panel()
        for cb in self.ctx.on_language:
            cb()

    def rebuild_panel(self):
        old = self.panel
        tab = old.current
        self.panel = PanelView(self.ctx, self)
        self.panel.setStyleSheet(theme.STYLE)
        self.panel.setGeometry(0, 0, PANEL_W, self.height() if self.expanded else panel_h(tab, self.panel.pages.get(tab)))
        if tab not in visible_tabs():
            tab = visible_tabs()[0]
        self.panel.show_tab(tab)
        old.hide()
        old.deleteLater()
        if self.expanded:
            self.panel.show()
            self.panel.on_shown()
        else:
            self.panel.hide()
        self.pill.update()

    def _settle(self, tucked):
        """Durumu ve boyutu animasyonsuz, tutarli hale getirir (gizle/goster gecislerinden sonra)."""
        self.anim.stop()
        self._tuck_t.stop()
        self._peek_t.stop()
        self._peeking = False
        self.pill.set_peek(None)
        self.tucked = bool(tucked) and self.auto_hide_on() and not self.expanded
        if self.tucked:
            self.pill.hide()
            self.setGeometry(self._tuck_rect())
            if hide_style() in ("notch", "pill"):
                self._notch_t.start()
        else:
            self._notch_t.stop()
            self.pill.show()
            self.setGeometry(self._rect(pw(), ph()))
        self.update()

    def on_game_mode(self, active, reason):
        mon = self.ctx.sysmon._t
        if active:
            mon.stop()
            self._tuck_t.stop()
            self._notch_t.stop()
            if reason == "manual" and self.isVisible():
                # once kisa bir mesaj goster, sonra gizlen
                self.collapse(force=True)
                self.tucked = False
                self.pill.show()
                self._peeking = True
                self.pill.set_peek(t("game.on"))
                self._animate(self._rect(peekw(), ph()))
                QTimer.singleShot(2200, self._hide_for_game)
            else:
                self.collapse(force=True)
                self.hide()
        else:
            mon.start()
            # otomatik gizle aciksa centik olarak, degilse hap olarak geri gel
            self._settle(tucked=self.auto_hide_on())
            self.show()
            n = self.ctx.game.take_missed()
            if n:
                QTimer.singleShot(400, lambda: self.peek(t("game.missed", n=n)))

    def _hide_for_game(self):
        if self.ctx.game.active and not self.expanded:
            self._settle(tucked=False)
            self.hide()

    def toggle_search(self):
        self._to_cursor_screen()
        if not self.isVisible():
            self._settle(tucked=False)
            self.show()
        if self.expanded and self.panel.current == "search":
            self.collapse(force=True)
            return
        self.expand("search")
        self.raise_()
        self.activateWindow()
        QTimer.singleShot(260, self.panel.pages["search"].focus_input)

    def open_ask(self):
        """Kisayol: yapay zeka sekmesini 'Sor' modunda ac (acikken tekrar basinca kapat)."""
        page = self.panel.pages.get("ai")
        if self.expanded and self.panel.current == "ai" and page and page.mode() == "ask":
            self.collapse()
            return
        if page:
            page.set_mode("ask", fit=False)
        self.open_panel("ai")

    def open_panel(self, tab=None):
        self._to_cursor_screen()
        if not self.isVisible():
            self._settle(tucked=False)
            self.show()
        self.expand(tab)
        self.raise_()
        self.activateWindow()

    # ------------------------------------------------------------ kisa bildirim
    def peek(self, text):
        game = getattr(self.ctx, "game", None)
        if game is not None and game.active and SETTINGS.data.get("game_quiet", True):
            game.note_missed()
            return
        if self.expanded or not self.isVisible():
            return
        self._tuck_t.stop()
        if self.tucked:
            self.tucked = False
            self.pill.show()
        self._peeking = True
        self.pill.set_peek(text)
        self._animate(self._rect(peekw(), ph()))
        self._peek_t.start(4500)

    def _end_peek(self):
        self._peeking = False
        self.pill.set_peek(None)
        if not self.expanded:
            self._animate(self._rect(pw(), ph()))

    # ------------------------------------------------------------ olaylar
    def _click_mode(self):
        """Otomatik gizlede 'once ada' secilmisse panel tiklayinca acilir."""
        return self.auto_hide_on() and SETTINGS.data.get("hover_open", "panel") == "pill"

    def enterEvent(self, e):
        self._collapse_t.stop()
        self._tuck_t.stop()
        self.ctx.capture.remember_foreground()
        if self._click_mode():
            if self.tucked:
                self.untuck()     # centik -> ada; panel tiklayinca
        elif not self.expanded:
            # dogrudan panel: centikten/adadan panel acilir
            self._expand_t.start(int(SETTINGS.data.get("hover_delay", 150)))
        super().enterEvent(e)

    def mousePressEvent(self, e):
        if not self.expanded and e.button() == Qt.MouseButton.LeftButton:
            self._expand_t.stop()
            self.expand()
            return
        super().mousePressEvent(e)

    def leaveEvent(self, e):
        self._expand_t.stop()
        if self.expanded:
            self._collapse_t.start(int(SETTINGS.data.get("collapse_delay", 450)))
        else:
            self.schedule_tuck()
        super().leaveEvent(e)

    def changeEvent(self, e):
        if e.type() == e.Type.ActivationChange and not self.isActiveWindow() and self.expanded:
            if not self.geometry().contains(QCursor.pos()) and not self.pinned:
                QTimer.singleShot(150, lambda: self.collapse(force=QApplication.activePopupWidget() is None
                                                             and not self.geometry().contains(QCursor.pos())))
        super().changeEvent(e)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.collapse(force=True)
            return
        super().keyPressEvent(e)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
            self._collapse_t.stop()
            self.expand("shelf")

    def dragMoveEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dragLeaveEvent(self, e):
        self._collapse_t.start(900)

    def dropEvent(self, e):
        paths = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if paths:
            self.ctx.shelf.add(paths)
            e.acceptProposedAction()
