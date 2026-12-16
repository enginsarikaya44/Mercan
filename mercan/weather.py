"""Hava durumu (Open-Meteo, anahtarsiz) + kendi cizdigimiz hava ikonlari."""
import json
import math
import threading
import time
import urllib.parse
import urllib.request

from PyQt6.QtCore import QObject, QTimer, QRectF, QPointF, Qt, pyqtSignal
from PyQt6.QtGui import QPainter, QPainterPath, QColor, QPen, QPixmap, QIcon, QPolygonF

from .config import SETTINGS
from .i18n import t, lang

UA = {"User-Agent": "Mercan/0.2 (desktop island)"}

# WMO kodu -> (tur, TR, EN)
CODES = {
    0: ("clear", "Açık", "Clear"), 1: ("partly", "Az bulutlu", "Mostly clear"),
    2: ("partly", "Parçalı bulutlu", "Partly cloudy"), 3: ("cloudy", "Kapalı", "Overcast"),
    45: ("fog", "Sisli", "Fog"), 48: ("fog", "Kırağılı sis", "Rime fog"),
    51: ("drizzle", "Hafif çisenti", "Light drizzle"), 53: ("drizzle", "Çisenti", "Drizzle"),
    55: ("drizzle", "Yoğun çisenti", "Dense drizzle"), 56: ("drizzle", "Dondurucu çisenti", "Freezing drizzle"),
    57: ("drizzle", "Dondurucu çisenti", "Freezing drizzle"),
    61: ("rain", "Hafif yağmur", "Light rain"), 63: ("rain", "Yağmur", "Rain"),
    65: ("rain", "Kuvvetli yağmur", "Heavy rain"), 66: ("rain", "Dondurucu yağmur", "Freezing rain"),
    67: ("rain", "Dondurucu yağmur", "Freezing rain"),
    71: ("snow", "Hafif kar", "Light snow"), 73: ("snow", "Kar", "Snow"), 75: ("snow", "Yoğun kar", "Heavy snow"),
    77: ("snow", "Kar taneleri", "Snow grains"),
    80: ("rain", "Sağanak", "Showers"), 81: ("rain", "Sağanak", "Showers"), 82: ("rain", "Şiddetli sağanak", "Violent showers"),
    85: ("snow", "Kar sağanağı", "Snow showers"), 86: ("snow", "Kar sağanağı", "Snow showers"),
    95: ("storm", "Gök gürültülü fırtına", "Thunderstorm"),
    96: ("storm", "Dolu ile fırtına", "Storm with hail"), 99: ("storm", "Dolu ile fırtına", "Storm with hail"),
}


def describe(code):
    kind, tr, en = CODES.get(int(code), ("cloudy", "Bulutlu", "Cloudy"))
    return kind, (tr if lang() == "tr" else en)


def fmt_temp(c):
    if c is None:
        return "–"
    if SETTINGS.data.get("temp_unit", "C") == "F":
        return f"{round(c * 9 / 5 + 32)}°"
    return f"{round(c)}°"


def _get(url, timeout=10):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 - sabit https adresleri
        return json.loads(r.read(4 * 1024 * 1024).decode("utf-8"))


def geocode(name):
    q = urllib.parse.urlencode({"name": name, "count": 6, "language": lang(), "format": "json"})
    data = _get("https://geocoding-api.open-meteo.com/v1/search?" + q)
    out = []
    for r in data.get("results", []) or []:
        label = ", ".join(x for x in (r.get("name"), r.get("admin1"), r.get("country")) if x)
        out.append({"name": r.get("name"), "label": label, "lat": r["latitude"], "lon": r["longitude"]})
    return out


def ip_location():
    for url, f in (("https://ipapi.co/json/", lambda d: (d.get("latitude"), d.get("longitude"), d.get("city"))),
                   ("https://ipwho.is/", lambda d: (d.get("latitude"), d.get("longitude"), d.get("city")))):
        try:
            lat, lon, city = f(_get(url, 6))
            if lat is not None and lon is not None:
                return {"name": city or "?", "lat": lat, "lon": lon}
        except Exception:
            continue
    return None


def forecast(lat, lon):
    q = urllib.parse.urlencode({
        "latitude": lat, "longitude": lon, "timezone": "auto", "forecast_days": 7,
        "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m,is_day",
        "hourly": "temperature_2m,weather_code,is_day,precipitation_probability,wind_gusts_10m",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
    })
    return _get("https://api.open-meteo.com/v1/forecast?" + q)


class WeatherService(QObject):
    updated = pyqtSignal(dict)
    failed = pyqtSignal()
    alert = pyqtSignal(str, str)  # baslik, metin

    def __init__(self):
        super().__init__()
        self.data = None
        self.place = SETTINGS.data.get("weather_place")  # {"name","lat","lon"} ya da None=IP
        self._busy = False
        self._t = QTimer(self, interval=15 * 60 * 1000, timeout=self.refresh)
        self._t.start()
        self._done.connect(self._finish)
        QTimer.singleShot(1500, self.refresh)

    _done = pyqtSignal(object)

    def set_place(self, place):
        self.place = place
        SETTINGS.data["weather_place"] = place
        SETTINGS.save()
        self.refresh()

    def refresh(self):
        if self._busy:
            return
        self._busy = True
        threading.Thread(target=self._work, daemon=True).start()

    def _work(self):
        try:
            place = self.place or ip_location()
            if not place:
                raise RuntimeError("no location")
            data = forecast(place["lat"], place["lon"])
            data["_place"] = place
            data["_ts"] = time.time()
            self._done.emit(data)
        except Exception:
            self._done.emit(None)

    def _finish(self, data):
        self._busy = False
        if data:
            self.data = data
            self.updated.emit(data)
            try:
                self.check_alerts(data)
            except Exception:
                pass
        else:
            self.failed.emit()

    # ------------------------------------------------------------ uyarilar
    def check_alerts(self, d):
        """Yaklasan yagmur/kar, firtina, kuvvetli ruzgar ve asiri sicaklik icin uyari.
        Ayni tur uyari 3 saat icinde tekrar gosterilmez."""
        if not SETTINGS.data.get("weather_alerts", True):
            return
        import time as _t
        h = d.get("hourly", {})
        times = h.get("time", [])
        cur = d.get("current", {})
        now_key = (cur.get("time") or "")[:13]
        start = next((i for i, tm in enumerate(times) if tm[:13] >= now_key), None)
        if start is None:
            return
        cur_kind, _ = describe(cur.get("weather_code", 0))
        wet_now = cur_kind in ("rain", "drizzle", "snow", "storm")
        seen = SETTINGS.data.setdefault("weather_alert_seen", {})
        now = _t.time()

        def fire(key, title, body):
            if now - seen.get(key, 0) < 3 * 3600:
                return
            seen[key] = now
            SETTINGS.save()
            self.alert.emit(title, body)

        def hour_label(i):
            hh = int(times[i][11:13])
            return f"{hh % 12 or 12} {'AM' if hh < 12 else 'PM'}" if lang() == "en" else times[i][11:16]

        rng = range(start, min(start + 3, len(times)))
        codes = h.get("weather_code", [])
        probs = h.get("precipitation_probability") or [0] * len(times)
        gusts = h.get("wind_gusts_10m") or [0] * len(times)
        temps = h.get("temperature_2m") or [None] * len(times)
        for i in rng:
            k, desc = describe(codes[i])
            if k == "storm":
                fire("storm", t("walert.title"), t("walert.storm", h=hour_label(i)))
                break
        if not wet_now:
            for i in range(start, min(start + 2, len(times))):
                k, desc = describe(codes[i])
                if (probs[i] or 0) >= 60 and k in ("rain", "drizzle", "snow"):
                    key = "snow" if k == "snow" else "rain"
                    fire(key, t("walert.title"), t("walert." + key, h=hour_label(i), p=probs[i]))
                    break
        g = max((gusts[i] or 0) for i in rng) if rng else 0
        if g >= 60:
            fire("wind", t("walert.title"), t("walert.wind", v=round(g)))
        tv = [temps[i] for i in rng if temps[i] is not None]
        if tv and max(tv) >= 37:
            fire("heat", t("walert.title"), t("walert.heat", v=fmt_temp(max(tv))))
        if tv and min(tv) <= -8:
            fire("cold", t("walert.title"), t("walert.cold", v=fmt_temp(min(tv))))


# ====================================================================== ikonlar
def _cloud_path(cx, cy, w):
    p = QPainterPath()
    h = w * 0.55
    p.addRoundedRect(QRectF(cx - w / 2, cy - h * 0.15, w, h * 0.55), h * 0.27, h * 0.27)
    p.addEllipse(QPointF(cx - w * 0.15, cy - h * 0.05), w * 0.22, w * 0.22)
    p.addEllipse(QPointF(cx + w * 0.12, cy - h * 0.2), w * 0.28, w * 0.28)
    p.setFillRule(Qt.FillRule.WindingFill)
    return p.simplified()


def _sun(p, cx, cy, r):
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#FFC845"))
    p.drawEllipse(QPointF(cx, cy), r, r)
    pen = QPen(QColor("#FFC845"), max(1.0, r * 0.22))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    for i in range(8):
        a = i * math.pi / 4
        p.drawLine(QPointF(cx + math.cos(a) * r * 1.45, cy + math.sin(a) * r * 1.45),
                   QPointF(cx + math.cos(a) * r * 1.85, cy + math.sin(a) * r * 1.85))
    p.setPen(Qt.PenStyle.NoPen)


def _moon(p, cx, cy, r):
    m = QPainterPath()
    m.addEllipse(QPointF(cx, cy), r, r)
    cut = QPainterPath()
    cut.addEllipse(QPointF(cx + r * 0.55, cy - r * 0.35), r * 0.85, r * 0.85)
    p.setPen(Qt.PenStyle.NoPen)
    p.fillPath(m.subtracted(cut), QColor("#E9E3FF"))


def draw_weather(p: QPainter, rect: QRectF, kind: str, day=True):
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    s = min(rect.width(), rect.height())
    cx, cy = rect.center().x(), rect.center().y()
    from . import theme
    cloud_col = QColor("#F2F0FA" if theme.DARK else "#B8B0CE")
    if kind == "clear":
        (_sun if day else _moon)(p, cx, cy, s * 0.24)
    elif kind == "partly":
        (_sun if day else _moon)(p, cx - s * 0.12, cy - s * 0.12, s * 0.19)
        p.fillPath(_cloud_path(cx + s * 0.06, cy + s * 0.1, s * 0.62), cloud_col)
    elif kind == "fog":
        pen = QPen(QColor("#D9D4EA" if theme.DARK else "#9C95B4"), s * 0.08)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        for i, (a, b) in enumerate(((0.2, 0.8), (0.12, 0.7), (0.3, 0.88))):
            y = rect.top() + s * (0.32 + i * 0.18)
            p.drawLine(QPointF(rect.left() + s * a, y), QPointF(rect.left() + s * b, y))
    else:
        top = kind in ("cloudy",)
        cyc = cy if top else cy - s * 0.1
        col = cloud_col if kind in ("cloudy", "drizzle", "snow") else QColor("#C9C3DD" if theme.DARK else "#8E86A8")
        p.fillPath(_cloud_path(cx, cyc, s * 0.78), col)
        by = cyc + s * 0.24
        if kind in ("rain", "drizzle"):
            pen = QPen(QColor("#6FB7FF"), s * 0.07)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            n = 3 if kind == "rain" else 2
            for i in range(n):
                x = cx + (i - (n - 1) / 2) * s * 0.2
                p.drawLine(QPointF(x, by), QPointF(x - s * 0.06, by + s * (0.16 if kind == "rain" else 0.1)))
        elif kind == "snow":
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("white" if theme.DARK else "#7FA8E0"))
            for i in range(3):
                x = cx + (i - 1) * s * 0.2
                p.drawEllipse(QPointF(x, by + s * 0.08 + (i % 2) * s * 0.06), s * 0.045, s * 0.045)
        elif kind == "storm":
            bolt = QPolygonF([QPointF(cx + s * 0.02, by - s * 0.04), QPointF(cx - s * 0.1, by + s * 0.12),
                              QPointF(cx - s * 0.01, by + s * 0.12), QPointF(cx - s * 0.07, by + s * 0.27),
                              QPointF(cx + s * 0.1, by + s * 0.06), QPointF(cx + s * 0.01, by + s * 0.06),
                              QPointF(cx + s * 0.07, by - s * 0.04)])
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#FFC845"))
            p.drawPolygon(bolt)
    p.restore()


def weather_icon(kind, day=True, size=22):
    pm = QPixmap(size * 2, size * 2)
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    draw_weather(p, QRectF(0, 0, size, size), kind, day)
    p.end()
    return QIcon(pm)
