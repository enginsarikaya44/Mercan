import datetime as dt
import threading

from PyQt6.QtCore import Qt, QRectF, QSize, pyqtSignal
from PyQt6.QtGui import QPainter
from PyQt6.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QGridLayout, QLineEdit, QLabel, QPushButton,
                             QListWidget, QListWidgetItem, QFrame)

from .. import theme
from ..config import SETTINGS
from ..i18n import t, day_name, lang
from ..weather import describe, fmt_temp, draw_weather, geocode
from . import muted


class WIcon(QWidget):
    def __init__(self, size):
        super().__init__()
        self.setFixedSize(size, size)
        self.kind, self.day = None, True

    def set(self, kind, day=True):
        self.kind, self.day = kind, day
        self.update()

    def paintEvent(self, _):
        if self.kind:
            p = QPainter(self)
            draw_weather(p, QRectF(self.rect()), self.kind, self.day)


class Cell(QFrame):
    def __init__(self, w=54):
        super().__init__()
        self.setFixedWidth(w)
        self.setStyleSheet(theme.card_style("Cell").replace("14px", "12px"))
        lay = QVBoxLayout(self)
        lay.setContentsMargins(2, 6, 2, 6)
        lay.setSpacing(2)
        self.top = muted("", 11)
        self.top.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icon = WIcon(26)
        self.main = QLabel("")
        self.main.setFont(theme.ui_font(13, bold=True))
        self.main.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.sub = muted("", 10)
        self.sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.top)
        lay.addWidget(self.icon, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addWidget(self.main)
        lay.addWidget(self.sub)


class WeatherPage(QWidget):
    _results = pyqtSignal(list)

    def __init__(self, ctx, panel):
        super().__init__()
        self.ctx = ctx
        self.svc = ctx.weather
        root = QVBoxLayout(self)
        root.setContentsMargins(4, 2, 4, 0)
        root.setSpacing(8)

        top = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText(t("weather.search"))
        self.search.returnPressed.connect(self._search)
        top.addWidget(self.search, 1)
        self.unit = QPushButton("°C / °F")
        self.unit.setToolTip(t("weather.unit"))
        self.unit.clicked.connect(self._toggle_unit)
        top.addWidget(self.unit)
        refresh = QPushButton("⟳")
        refresh.clicked.connect(self.svc.refresh)
        top.addWidget(refresh)
        root.addLayout(top)

        self.results = QListWidget()
        self.results.setMaximumHeight(150)
        self.results.hide()
        self.results.itemClicked.connect(self._pick)
        root.addWidget(self.results)

        body = QHBoxLayout()
        body.setSpacing(16)
        now = QVBoxLayout()
        now.setSpacing(2)
        row = QHBoxLayout()
        self.big_icon = WIcon(78)
        row.addWidget(self.big_icon)
        self.temp = QLabel("–")
        self.temp.setFont(theme.ui_font(46, bold=True))
        row.addWidget(self.temp)
        row.addStretch(1)
        now.addLayout(row)
        self.place = QLabel("")
        self.place.setFont(theme.ui_font(14, bold=True))
        self.desc = QLabel(t("weather.loading"))
        self.desc.setStyleSheet(f"color: {theme.ACCENT_2};")
        self.details = muted("", 11)
        now.addWidget(self.place)
        now.addWidget(self.desc)
        now.addWidget(self.details)
        now.addStretch(1)
        now.addWidget(muted(t("weather.source"), 10))
        body.addLayout(now, 4)

        right = QVBoxLayout()
        right.setSpacing(8)
        hours = QHBoxLayout()
        hours.setSpacing(5)
        self.hour_cells = [Cell(46) for _ in range(8)]
        for c in self.hour_cells:
            hours.addWidget(c)
        right.addLayout(hours)
        days = QHBoxLayout()
        days.setSpacing(5)
        self.day_cells = [Cell(50) for _ in range(7)]
        for c in self.day_cells:
            days.addWidget(c)
        right.addLayout(days)
        right.addStretch(1)
        body.addLayout(right, 6)
        root.addLayout(body, 1)

        self.svc.updated.connect(self._show)
        self.svc.failed.connect(self._failed)
        self._results.connect(self._show_results)
        if self.svc.data:
            self._show(self.svc.data)

    def _failed(self):
        if not self.svc.data:
            self.desc.setText(t("weather.error"))

    def on_shown(self):
        if self.svc.data:
            self._show(self.svc.data)

    def _toggle_unit(self):
        SETTINGS.data["temp_unit"] = "F" if SETTINGS.data.get("temp_unit", "C") == "C" else "C"
        SETTINGS.save()
        if self.svc.data:
            self._show(self.svc.data)
            self.svc.updated.emit(self.svc.data)

    def _search(self):
        q = self.search.text().strip()
        if not q:
            self.results.hide()
            self.svc.set_place(None)
            return

        def work():
            try:
                self._results.emit(geocode(q))
            except Exception:
                self._results.emit([])
        threading.Thread(target=work, daemon=True).start()

    def _show_results(self, res):
        self.results.clear()
        for r in res:
            it = QListWidgetItem(r["label"])
            it.setData(Qt.ItemDataRole.UserRole, {"name": r["name"], "lat": r["lat"], "lon": r["lon"]})
            self.results.addItem(it)
        self.results.setVisible(bool(res))

    def _pick(self, it):
        self.results.hide()
        self.search.clear()
        self.desc.setText(t("weather.loading"))
        self.svc.set_place(it.data(Qt.ItemDataRole.UserRole))

    def _show(self, d):
        cur = d.get("current", {})
        kind, text = describe(cur.get("weather_code", 3))
        day = bool(cur.get("is_day", 1))
        self.big_icon.set(kind, day)
        self.temp.setText(fmt_temp(cur.get("temperature_2m")))
        place = d.get("_place", {})
        self.place.setText(place.get("name") or "")
        self.desc.setText(text)
        daily = d.get("daily", {})
        rain = (daily.get("precipitation_probability_max") or [None])[0]
        parts = [t("weather.feels", v=fmt_temp(cur.get("apparent_temperature"))),
                 t("weather.humidity", v=cur.get("relative_humidity_2m", "–")),
                 t("weather.wind", v=round(cur.get("wind_speed_10m", 0)))]
        if rain is not None:
            parts.append(t("weather.rain", v=rain))
        self.details.setText("   ".join(parts))

        h = d.get("hourly", {})
        times = h.get("time", [])
        now_key = cur.get("time", "")[:13]
        start = next((i for i, tm in enumerate(times) if tm[:13] >= now_key), 0)
        for j, c in enumerate(self.hour_cells):
            i = start + j
            if i >= len(times):
                c.hide()
                continue
            c.show()
            hour = int(times[i][11:13])
            c.top.setText(t("weather.now") if j == 0 else f"{hour % 12 or 12}{'a' if hour < 12 else 'p'}")
            k, _ = describe(h["weather_code"][i])
            c.icon.set(k, bool(h.get("is_day", [1] * len(times))[i]))
            c.main.setText(fmt_temp(h["temperature_2m"][i]))
            pp = (h.get("precipitation_probability") or [None] * len(times))[i]
            c.sub.setText(("%" + str(pp) if lang() == "tr" else f"{pp}%") if pp else "")
        dtimes = daily.get("time", [])
        for j, c in enumerate(self.day_cells):
            if j >= len(dtimes):
                c.hide()
                continue
            c.show()
            date = dt.date.fromisoformat(dtimes[j])
            c.top.setText(t("weather.today") if j == 0 else day_name(date))
            k, desc = describe(daily["weather_code"][j])
            c.icon.set(k, True)
            c.setToolTip(desc)
            c.main.setText(fmt_temp(daily["temperature_2m_max"][j]))
            c.sub.setText(fmt_temp(daily["temperature_2m_min"][j]))
