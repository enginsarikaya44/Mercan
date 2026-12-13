"""Pano gecmisi, dosya rafi, notlar, bildirim ve hatirlatici depolari."""
import datetime as dt
import hashlib
import re
import time
import uuid
from pathlib import Path

from PyQt6.QtCore import QObject, QTimer, QMimeData, QUrl, pyqtSignal
from PyQt6.QtGui import QGuiApplication, QImage

from .config import JsonStore, CLIP_IMG_DIR
from .i18n import t

MAX_CLIPS = 200
LINK_RE = re.compile(r"^(https?://|www\.)\S+$", re.I)


def _debounced(parent, fn, ms=600):
    tm = QTimer(parent)
    tm.setSingleShot(True)
    tm.setInterval(ms)
    tm.timeout.connect(fn)
    return tm


# ====================================================================== pano
class ClipboardStore(QObject):
    changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.store = JsonStore("clipboard.json", [])
        self.items = [i for i in self.store.data if isinstance(i, dict)]
        self._suppress = False
        self._save = _debounced(self, self.store.save)
        self.cb = QGuiApplication.clipboard()
        self.cb.dataChanged.connect(self._on_change)

    def _persist(self):
        self.store.data = self.items
        self._save.start()
        self.changed.emit()

    @staticmethod
    def _excluded(mime: QMimeData):
        # Sifre yoneticileri bu bicimlerle "gecmise ekleme" der.
        for f in mime.formats():
            if "ExcludeClipboardContentFromMonitorProcessing" in f:
                return True
            if "CanIncludeInClipboardHistory" in f or "CanUploadToCloudClipboard" in f:
                d = bytes(mime.data(f))
                if d[:4] == b"\x00\x00\x00\x00":
                    return True
        return False

    def _on_change(self):
        if self._suppress:
            return
        mime = self.cb.mimeData()
        if mime is None or self._excluded(mime):
            return
        item = None
        if mime.hasUrls() and mime.urls() and all(u.isLocalFile() for u in mime.urls()):
            files = [u.toLocalFile() for u in mime.urls()]
            item = {"kind": "files", "files": files, "key": "f:" + "|".join(files)}
        elif mime.hasImage():
            img = mime.imageData()
            if isinstance(img, QImage) and not img.isNull():
                raw = bytes(img.constBits().asstring(img.sizeInBytes())) if img.sizeInBytes() < 80_000_000 else b""
                h = hashlib.sha1(raw).hexdigest()[:16]
                path = CLIP_IMG_DIR / f"{h}.png"
                if not path.exists():
                    img.save(str(path), "PNG")
                item = {"kind": "image", "path": str(path), "w": img.width(), "h": img.height(), "key": "i:" + h}
        elif mime.hasText():
            text = mime.text()
            if text.strip():
                kind = "link" if LINK_RE.match(text.strip()) else "text"
                item = {"kind": kind, "text": text[:20000], "key": "t:" + hashlib.sha1(text.encode("utf-8", "ignore")).hexdigest()}
        if item:
            self._add(item)

    def _add(self, item):
        existing = next((i for i in self.items if i.get("key") == item["key"]), None)
        if existing:
            self.items.remove(existing)
            existing["ts"] = time.time()
            self.items.insert(0, existing)
        else:
            item.update(id=uuid.uuid4().hex, ts=time.time(), pinned=False)
            self.items.insert(0, item)
        self._trim()
        self._persist()

    def _trim(self):
        while len(self.items) > MAX_CLIPS:
            victim = next((i for i in reversed(self.items) if not i.get("pinned")), None)
            if victim is None:
                break
            self._drop(victim)

    def _drop(self, item):
        self.items.remove(item)
        if item.get("kind") == "image":
            key = item.get("key")
            if not any(i.get("key") == key for i in self.items):
                try:
                    Path(item["path"]).unlink(missing_ok=True)
                except Exception:
                    pass

    def get(self, iid):
        return next((i for i in self.items if i.get("id") == iid), None)

    def copy(self, iid):
        item = self.get(iid)
        if not item:
            return
        mime = QMimeData()
        k = item["kind"]
        if k in ("text", "link"):
            mime.setText(item["text"])
        elif k == "image":
            mime.setImageData(QImage(item["path"]))
        elif k == "files":
            mime.setUrls([QUrl.fromLocalFile(f) for f in item["files"]])
        self._suppress = True
        self.cb.setMimeData(mime)
        QTimer.singleShot(300, self._unsuppress)
        self.items.remove(item)
        item["ts"] = time.time()
        self.items.insert(0, item)
        self._persist()

    def _unsuppress(self):
        self._suppress = False

    def toggle_pin(self, iid):
        item = self.get(iid)
        if item:
            item["pinned"] = not item.get("pinned")
            self._persist()

    def delete(self, iid):
        item = self.get(iid)
        if item:
            self._drop(item)
            self._persist()

    def clear(self):
        for i in [i for i in self.items if not i.get("pinned")]:
            self._drop(i)
        self._persist()


# ====================================================================== raf
class ShelfStore(QObject):
    changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.store = JsonStore("shelf.json", [])
        self.paths = [p for p in self.store.data if isinstance(p, str) and Path(p).exists()]

    def _persist(self):
        self.store.data = self.paths
        self.store.save()
        self.changed.emit()

    def add(self, paths):
        added = False
        for p in paths:
            p = str(Path(p))
            if p and Path(p).exists() and p not in self.paths:
                self.paths.append(p)
                added = True
        if added:
            self._persist()

    def remove(self, path):
        if path in self.paths:
            self.paths.remove(path)
            self._persist()

    def clear(self):
        self.paths = []
        self._persist()

    def mime(self, paths=None):
        m = QMimeData()
        m.setUrls([QUrl.fromLocalFile(p) for p in (paths or self.paths)])
        return m


# ====================================================================== notlar
class NotesStore(QObject):
    changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.store = JsonStore("notes.json", [])
        self.notes = [n for n in self.store.data if isinstance(n, dict)]
        self._save = _debounced(self, self.store.save, 500)

    def _persist(self, emit=True):
        self.notes.sort(key=lambda n: n.get("ts", 0), reverse=True)
        self.store.data = self.notes
        self._save.start()
        if emit:
            self.changed.emit()

    def new(self):
        n = {"id": uuid.uuid4().hex, "text": "", "ts": time.time()}
        self.notes.insert(0, n)
        self._persist()
        return n

    def update(self, nid, text):
        n = self.get(nid)
        if n and n["text"] != text:
            n["text"] = text
            n["ts"] = time.time()
            self._persist(emit=False)

    def get(self, nid):
        return next((n for n in self.notes if n["id"] == nid), None)

    def delete(self, nid):
        self.notes = [n for n in self.notes if n["id"] != nid]
        self._persist()

    def flush(self):
        self.store.data = self.notes
        self.store.save()


# ====================================================================== hatirlatici
_DUR_RE = re.compile(
    r"(\d+(?:[.,]\d+)?)\s*(saniye\w*|sn|sec\w*|dakika\w*|dk|min\w*|saat\w*|sa|hours?|hrs?|h|m|s)\b",
    re.I)
_CLOCK_RE = re.compile(r"\b([01]?\d|2[0-3])[:.]([0-5]\d)\b")
_FILLER = re.compile(r"\b(sonra|later|in|için|icin|at|de|da|yarın|yarin|tomorrow)\b", re.I)


def parse_reminder(text, now=None):
    """'10dk cay', '18:30 toplanti', '1 saat 30 dk mola', 'yarin 09:00 ...'
    -> (zaman_damgasi, mesaj) ya da None."""
    now = now or dt.datetime.now()
    s = text.strip()
    if not s:
        return None
    total = 0.0
    for m in _DUR_RE.finditer(s):
        val = float(m.group(1).replace(",", "."))
        unit = m.group(2).lower()
        if unit.startswith(("sa", "h")) and not unit.startswith("san"):
            total += val * 3600
        elif unit.startswith(("dak", "dk", "min")) or unit == "m":
            total += val * 60
        else:
            total += val
    if total > 0:
        msg = _DUR_RE.sub("", s)
        when = now + dt.timedelta(seconds=total)
    else:
        m = _CLOCK_RE.search(s)
        if not m:
            return None
        when = now.replace(hour=int(m.group(1)), minute=int(m.group(2)), second=0, microsecond=0)
        if re.search(r"\b(yarın|yarin|tomorrow)\b", s, re.I) or when <= now:
            when += dt.timedelta(days=1)
        msg = _CLOCK_RE.sub("", s)
    msg = re.sub(r"\s+", " ", _FILLER.sub("", msg)).strip(" ,.-")
    return when.timestamp(), msg or t("notif.reminder")


class NotificationCenter(QObject):
    """Kendi bildirim gecmisi + hatirlaticilar/zamanlayicilar."""
    notified = pyqtSignal(str, str)  # baslik, metin
    changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.hist_store = JsonStore("notifications.json", [])
        self.rem_store = JsonStore("reminders.json", [])
        self.history = [h for h in self.hist_store.data if isinstance(h, dict)][:100]
        self.reminders = [r for r in self.rem_store.data if isinstance(r, dict)]
        self._tick = QTimer(self)
        self._tick.timeout.connect(self._check)
        self._tick.start(1000)
        self._battery_warned = False
        self._bat = QTimer(self)
        self._bat.timeout.connect(self._check_battery)
        self._bat.start(60_000)

    def notify(self, title, body=""):
        self.history.insert(0, {"title": title, "body": body, "ts": time.time()})
        self.history = self.history[:100]
        self.hist_store.data = self.history
        self.hist_store.save()
        self.notified.emit(title, body)
        self.changed.emit()

    def clear_history(self):
        self.history = []
        self.hist_store.data = []
        self.hist_store.save()
        self.changed.emit()

    def add_reminder(self, when_ts, text, kind="reminder"):
        r = {"id": uuid.uuid4().hex, "when": when_ts, "text": text, "kind": kind}
        self.reminders.append(r)
        self.reminders.sort(key=lambda x: x["when"])
        self._save_rem()
        return r

    def add_timer(self, minutes):
        return self.add_reminder(time.time() + minutes * 60, t("notif.timer_done", m=minutes), "timer")

    def cancel(self, rid):
        self.reminders = [r for r in self.reminders if r["id"] != rid]
        self._save_rem()

    def _save_rem(self):
        self.rem_store.data = self.reminders
        self.rem_store.save()
        self.changed.emit()

    def _check(self):
        now = time.time()
        due = [r for r in self.reminders if r["when"] <= now]
        if not due:
            return
        self.reminders = [r for r in self.reminders if r["when"] > now]
        self._save_rem()
        for r in due:
            title = t("notif.timer") if r.get("kind") == "timer" else t("notif.reminder")
            self.notify(title, r["text"])

    def _check_battery(self):
        from .system import battery
        b = battery()
        if not b:
            return
        pct, charging = b
        if pct <= 20 and not charging and not self._battery_warned:
            self._battery_warned = True
            self.notify(t("notif.battery_low", p=pct))
        elif pct > 25 or charging:
            self._battery_warned = False
