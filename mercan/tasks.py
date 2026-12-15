"""Yapilacaklar: gune bagli gorevler. Saatli gorevler icin hatirlatici kurulur."""
import datetime as dt
import re
import time
import uuid

from PyQt6.QtCore import QObject, pyqtSignal

from .config import JsonStore

TIME_RE = re.compile(r"(?:^|\s)([01]?\d|2[0-3])[:.]([0-5]\d)(?=\s|$)")


def split_time(text):
    """'14:30 Toplanti' ya da 'Toplanti 14:30' -> ('14:30', 'Toplanti')."""
    m = TIME_RE.search(text)
    if not m:
        return "", text.strip()
    hhmm = f"{int(m.group(1)):02d}:{m.group(2)}"
    rest = (text[:m.start()] + " " + text[m.end():]).strip()
    return hhmm, re.sub(r"\s+", " ", rest) or hhmm


class TaskStore(QObject):
    changed = pyqtSignal()

    def __init__(self, notes_center):
        super().__init__()
        self.nc = notes_center
        self.store = JsonStore("tasks.json", [])
        self.tasks = [t for t in self.store.data if isinstance(t, dict)]

    def _save(self):
        self.store.data = self.tasks
        self.store.save()
        self.changed.emit()

    def for_day(self, day: dt.date):
        key = day.isoformat()
        items = [t for t in self.tasks if t.get("date") == key]
        return sorted(items, key=lambda t: (t.get("done", False), t.get("time") or "99:99", t.get("ts", 0)))

    def days_with_tasks(self, year, month):
        prefix = f"{year:04d}-{month:02d}-"
        out = {}
        for t in self.tasks:
            d = t.get("date", "")
            if d.startswith(prefix):
                out.setdefault(int(d[-2:]), []).append(t)
        return out

    def add(self, text, day: dt.date):
        hhmm, title = split_time(text)
        if not title:
            return None
        task = {"id": uuid.uuid4().hex, "title": title, "date": day.isoformat(), "time": hhmm,
                "done": False, "ts": time.time(), "reminder": None}
        self._schedule(task)
        self.tasks.append(task)
        self._save()
        return task

    def _schedule(self, task):
        if not task.get("time") or task.get("done"):
            return
        h, m = map(int, task["time"].split(":"))
        d = dt.date.fromisoformat(task["date"])
        when = dt.datetime(d.year, d.month, d.day, h, m).timestamp()
        if when > time.time():
            r = self.nc.add_reminder(when, task["title"], "task")
            task["reminder"] = r["id"]

    def _unschedule(self, task):
        if task.get("reminder"):
            self.nc.cancel(task["reminder"])
            task["reminder"] = None

    def toggle(self, tid):
        for t in self.tasks:
            if t["id"] == tid:
                t["done"] = not t.get("done")
                if t["done"]:
                    self._unschedule(t)
                else:
                    self._schedule(t)
                break
        self._save()

    def delete(self, tid):
        for t in list(self.tasks):
            if t["id"] == tid:
                self._unschedule(t)
                self.tasks.remove(t)
        self._save()

    def today_summary(self):
        items = [t for t in self.for_day(dt.date.today()) if not t.get("done")]
        return len(items), next((t for t in items if t.get("time")), None)
