"""Geri sayim zamanlayicisi ve kronometre. Durum kaydedilir; uygulama kapanip acilsa da devam eder."""
import time

from PyQt6.QtCore import QObject, QTimer, pyqtSignal

from .config import SETTINGS


def fmt_clock(sec, tenths=False):
    sec = max(0.0, sec)
    whole = int(sec)
    h, rem = divmod(whole, 3600)
    m, s = divmod(rem, 60)
    out = f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"
    if tenths:
        out += f".{int((sec - whole) * 10)}"
    return out


class TimerService(QObject):
    changed = pyqtSignal()
    finished = pyqtSignal(int)  # toplam saniye

    def __init__(self):
        super().__init__()
        st = SETTINGS.data.get("timer_state") or {}
        # geri sayim
        self.total = float(st.get("total", 300))
        self.state = st.get("state", "idle")          # idle | running | paused | done
        self.end_ts = float(st.get("end_ts", 0))
        self.paused_left = float(st.get("paused_left", self.total))
        # kronometre
        self.sw_running = bool(st.get("sw_running", False))
        self.sw_start = float(st.get("sw_start", 0))
        self.sw_acc = float(st.get("sw_acc", 0))
        self.laps = list(st.get("laps", []))

        self._tick = QTimer(self, interval=100, timeout=self._on_tick)
        if self.state == "running" and self.end_ts <= time.time():
            # kapaliyken bitmis
            QTimer.singleShot(1500, self._finish)
        self._sync_tick()

    # ------------------------------------------------------------ kayit
    def _save(self):
        SETTINGS.data["timer_state"] = {
            "total": self.total, "state": self.state, "end_ts": self.end_ts, "paused_left": self.paused_left,
            "sw_running": self.sw_running, "sw_start": self.sw_start, "sw_acc": self.sw_acc, "laps": self.laps[-50:],
        }
        SETTINGS.save()

    def _sync_tick(self):
        if self.state == "running" or self.sw_running:
            if not self._tick.isActive():
                self._tick.start()
        else:
            self._tick.stop()

    def _on_tick(self):
        if self.state == "running" and self.remaining() <= 0:
            self._finish()
            return
        self.changed.emit()

    # ------------------------------------------------------------ geri sayim
    def remaining(self):
        if self.state == "running":
            return max(0.0, self.end_ts - time.time())
        if self.state == "paused":
            return self.paused_left
        if self.state == "done":
            return 0.0
        return self.total

    def progress(self):
        return 0.0 if self.total <= 0 else 1 - self.remaining() / self.total

    def set_total(self, seconds):
        self.total = max(1.0, float(seconds))
        self.state = "idle"
        self.paused_left = self.total
        self._save()
        self._sync_tick()
        self.changed.emit()

    def start(self, seconds=None):
        if seconds is not None:
            self.total = max(1.0, float(seconds))
            self.paused_left = self.total
        left = self.paused_left if self.state == "paused" else self.total
        if self.state == "done":
            left = self.total
        self.end_ts = time.time() + left
        self.state = "running"
        self._save()
        self._sync_tick()
        self.changed.emit()

    def pause(self):
        if self.state != "running":
            return
        self.paused_left = self.remaining()
        self.state = "paused"
        self._save()
        self._sync_tick()
        self.changed.emit()

    def toggle(self):
        if self.state == "running":
            self.pause()
        else:
            self.start()

    def reset(self):
        self.state = "idle"
        self.paused_left = self.total
        self._save()
        self._sync_tick()
        self.changed.emit()

    def add(self, seconds):
        if self.state == "running":
            self.end_ts += seconds
            self.total += seconds
        elif self.state == "paused":
            self.paused_left += seconds
            self.total += seconds
        else:
            self.total = max(1.0, self.total + seconds)
            self.paused_left = self.total
            self.state = "idle"
        self._save()
        self.changed.emit()

    def _finish(self):
        self.state = "done"
        self._save()
        self._sync_tick()
        self.changed.emit()
        self.finished.emit(int(self.total))

    # ------------------------------------------------------------ kronometre
    def sw_elapsed(self):
        return self.sw_acc + (time.time() - self.sw_start if self.sw_running else 0)

    def sw_toggle(self):
        if self.sw_running:
            self.sw_acc = self.sw_elapsed()
            self.sw_running = False
        else:
            self.sw_start = time.time()
            self.sw_running = True
        self._save()
        self._sync_tick()
        self.changed.emit()

    def sw_lap(self):
        if self.sw_running:
            self.laps.append(self.sw_elapsed())
            self._save()
            self.changed.emit()

    def sw_reset(self):
        self.sw_running = False
        self.sw_acc = 0
        self.laps = []
        self._save()
        self._sync_tick()
        self.changed.emit()

    # ------------------------------------------------------------ hap icin
    def pill_text(self):
        if self.state in ("running", "paused"):
            return ("⏸ " if self.state == "paused" else "") + fmt_clock(self.remaining())
        if self.sw_running:
            return fmt_clock(self.sw_elapsed())
        return ""
