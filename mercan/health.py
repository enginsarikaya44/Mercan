"""Su ve mola hatirlaticisi.

Su: belirli araliklarla hatirlatir, gunluk bardak sayisini tutar.
Mola: bilgisayar basinda kesintisiz aktif gecen sureyi sayar (klavye/fare);
5 dakikadan uzun hareketsizlik mola sayilir ve sayac sifirlanir.
"""
import ctypes
import datetime as dt
import time

from PyQt6.QtCore import QObject, QTimer, pyqtSignal

from .config import SETTINGS, IS_WIN
from .i18n import t

IDLE_BREAK_SEC = 5 * 60

DEFAULTS = {"water_on": True, "water_every": 60, "water_goal": 8,
            "break_on": True, "break_every": 50, "quiet_start": "23:00", "quiet_end": "08:00"}


def idle_seconds():
    if not IS_WIN:
        return 0.0
    from ctypes import wintypes

    class LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]
    li = LASTINPUTINFO()
    li.cbSize = ctypes.sizeof(li)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(li)):
        return 0.0
    return max(0, ctypes.windll.kernel32.GetTickCount() - li.dwTime) / 1000.0


class Health(QObject):
    changed = pyqtSignal()

    def __init__(self, notes_center, game=None):
        super().__init__()
        self.nc = notes_center
        self.game = game
        d = SETTINGS.data.setdefault("health", {})
        for k, v in DEFAULTS.items():
            d.setdefault(k, v)
        self.cfg = d
        today = dt.date.today().isoformat()
        if d.get("water_date") != today:
            d["water_date"], d["water_count"] = today, 0
        self.last_water = time.time()
        self.active_since = time.time()
        self.last_break_note = 0.0
        self._t = QTimer(self, interval=30_000, timeout=self._tick)
        self._t.start()

    # ------------------------------------------------------------ su
    @property
    def water(self):
        self._roll_day()
        return int(self.cfg.get("water_count", 0))

    def _roll_day(self):
        today = dt.date.today().isoformat()
        if self.cfg.get("water_date") != today:
            self.cfg["water_date"], self.cfg["water_count"] = today, 0
            SETTINGS.save()

    def add_water(self, n=1):
        self._roll_day()
        self.cfg["water_count"] = max(0, int(self.cfg.get("water_count", 0)) + n)
        if n > 0:
            self.last_water = time.time()
        SETTINGS.save()
        self.changed.emit()

    def set(self, key, value):
        self.cfg[key] = value
        SETTINGS.save()
        if key == "water_every":
            self.last_water = time.time()
        if key == "break_every":
            self.active_since = time.time()
        self.changed.emit()

    def next_water_in(self):
        return max(0, self.last_water + self.cfg["water_every"] * 60 - time.time())

    def active_minutes(self):
        return (time.time() - self.active_since) / 60

    # ------------------------------------------------------------ zamanlayici
    def _quiet(self):
        now = dt.datetime.now().strftime("%H:%M")
        a, b = self.cfg.get("quiet_start", "23:00"), self.cfg.get("quiet_end", "08:00")
        return (a <= now or now < b) if a > b else (a <= now < b)

    def _tick(self):
        idle = idle_seconds()
        now = time.time()
        if idle >= IDLE_BREAK_SEC:
            # uzun hareketsizlik = mola verildi
            self.active_since = now
            self.last_water = max(self.last_water, now - idle)
        if self._quiet() or (self.game is not None and self.game.active):
            return
        if self.cfg.get("water_on") and now - self.last_water >= self.cfg["water_every"] * 60 and idle < 120:
            self.last_water = now
            left = max(0, self.cfg["water_goal"] - self.water)
            body = t("health.water_body", n=self.water, g=self.cfg["water_goal"]) if left else t("health.water_done")
            self.nc.notify(t("health.water_title"), body)
        if (self.cfg.get("break_on") and self.active_minutes() >= self.cfg["break_every"]
                and now - self.last_break_note > 10 * 60 and idle < 60):
            self.last_break_note = now
            self.nc.notify(t("health.break_title"), t("health.break_body", m=int(self.active_minutes())))
        self.changed.emit()
