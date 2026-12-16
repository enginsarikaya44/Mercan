"""Senkronize sarki sozleri (LRCLIB, anahtarsiz). Sonuclar diske onbelleklenir."""
import bisect
import hashlib
import json
import re
import threading
import urllib.parse
import urllib.request

from PyQt6.QtCore import QObject, pyqtSignal

from .config import DATA_DIR

CACHE = DATA_DIR / "lyrics"
CACHE.mkdir(exist_ok=True)
API = "https://lrclib.net/api"
UA = {"User-Agent": "Mercan/0.4 (Windows dynamic island)"}

_JUNK = re.compile(r"\s*[\(\[][^)\]]*(official|video|lyric|audio|visualizer|hd|4k|remaster|live|mv|clip|klip|şarkı sözü)[^)\]]*[\)\]]",
                   re.I)
_TS = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\]")


def clean(title, artist):
    """YouTube tarzi basliklari temizle: 'Sanatci - Sarki (Official Video)'."""
    t = _JUNK.sub("", title or "").strip()
    a = re.sub(r"\s*-\s*Topic$", "", artist or "", flags=re.I).strip()
    if " - " in t:
        left, right = t.split(" - ", 1)
        if not a or a.lower() in left.lower() or left.lower() in a.lower():
            a, t = left.strip(), right.strip()
    t = re.sub(r"\s*(ft\.|feat\.).*$", "", t, flags=re.I).strip()
    return t, a


def parse_lrc(text):
    out = []
    for line in (text or "").splitlines():
        stamps = _TS.findall(line)
        words = _TS.sub("", line).strip()
        for m, s in stamps:
            out.append((int(m) * 60 + float(s), words))
    out.sort(key=lambda x: x[0])
    return out


def _get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=10) as r:  # noqa: S310 - sabit adres
        return json.loads(r.read(2 * 1024 * 1024).decode("utf-8"))


def fetch(title, artist, album="", duration=0):
    t, a = clean(title, artist)
    if not t:
        return None
    if a:
        q = {"track_name": t, "artist_name": a}
        if album:
            q["album_name"] = album
        if duration:
            q["duration"] = int(round(duration))
        try:
            d = _get(f"{API}/get?" + urllib.parse.urlencode(q))
            if d and (d.get("syncedLyrics") or d.get("plainLyrics")):
                return d
        except Exception:
            pass
    params = {"track_name": t}
    if a:
        params["artist_name"] = a
    try:
        res = _get(f"{API}/search?" + urllib.parse.urlencode(params))
    except Exception:
        res = []
    if not res and a:
        try:
            res = _get(f"{API}/search?" + urllib.parse.urlencode({"q": f"{a} {t}"}))
        except Exception:
            res = []
    if not res:
        return None

    def score(d):
        s = 0 if d.get("syncedLyrics") else 100
        if duration and d.get("duration"):
            s += abs(d["duration"] - duration)
        return s
    return min(res, key=score)


class Lyrics:
    def __init__(self, data=None):
        data = data or {}
        self.lines = parse_lrc(data.get("syncedLyrics"))
        self.times = [x[0] for x in self.lines]
        self.plain = [l for l in (data.get("plainLyrics") or "").splitlines() if l.strip()]
        self.instrumental = bool(data.get("instrumental"))

    @property
    def synced(self):
        return bool(self.lines)

    def index_at(self, pos):
        return bisect.bisect_right(self.times, pos + 0.25) - 1


class LyricsService(QObject):
    """Sarki degisince sozleri getirir. ready(key, Lyrics) yayinlar; bulunamazsa bos Lyrics."""
    ready = pyqtSignal(object, object)
    _done = pyqtSignal(object, object)

    def __init__(self):
        super().__init__()
        self.key = None
        self.current = None
        self._done.connect(self._finish)

    def request(self, title, artist, album="", duration=0):
        key = (title, artist)
        if key == self.key:
            return
        self.key = key
        self.current = None
        if not title:
            return
        h = hashlib.sha1(f"{title}|{artist}".encode("utf-8")).hexdigest()[:20]
        path = CACHE / f"{h}.json"
        if path.exists():
            try:
                self._finish(key, Lyrics(json.loads(path.read_text("utf-8"))))
                return
            except Exception:
                pass

        def work():
            data = None
            try:
                data = fetch(title, artist, album, duration)
            except Exception:
                data = None
            if data:
                try:
                    path.write_text(json.dumps({k: data.get(k) for k in
                                                ("syncedLyrics", "plainLyrics", "instrumental")},
                                               ensure_ascii=False), "utf-8")
                except Exception:
                    pass
            self._done.emit(key, Lyrics(data))
        threading.Thread(target=work, daemon=True).start()

    def _finish(self, key, lyr):
        if key != self.key:
            return  # bu arada sarki degisti
        self.current = lyr
        self.ready.emit(key, lyr)
