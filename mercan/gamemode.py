"""Oyun / tam ekran modu.

- Otomatik: adanin bulundugu ekranda tam ekran bir uygulama (oyun, video, sunum) one gelince ada gizlenir.
- Elle: Ctrl+Alt+G, tepsi menusu ya da Hizli ayarlar > Oyun modu.
Mod acikken bildirim sesleri ve ada mesajlari ertelenir; mod kapaninca ozet gosterilir.
"""
import ctypes

from PyQt6.QtCore import QObject, QTimer, pyqtSignal

from .config import SETTINGS, IS_WIN

SHELL_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Windows.UI.Core.CoreWindow",
                 "XamlExplorerHostIslandWindow", "TopLevelWindowForOverflowXamlIsland"}


def _fullscreen_on_primary(own=(), island_hwnd=0):
    """Adanin bulundugu ekranda (yoksa ana ekranda) on planda tam ekran bir pencere var mi?"""
    if not IS_WIN:
        return False
    from ctypes import wintypes
    u = ctypes.windll.user32
    u.MonitorFromWindow.restype = wintypes.HMONITOR
    u.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
    hwnd = u.GetForegroundWindow()
    if not hwnd or hwnd in own:
        return False
    mon = u.MonitorFromWindow(wintypes.HWND(hwnd), 2)
    target = u.MonitorFromWindow(wintypes.HWND(island_hwnd), 2) if island_hwnd else None
    # Ozel tam ekran Direct3D oyunlari (on plandaki pencere adanin ekranindaysa)
    try:
        st = ctypes.c_int(0)
        if ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(st)) == 0 and st.value == 3:
            if target is None or mon == target:
                return True
    except Exception:
        pass
    cls = ctypes.create_unicode_buffer(128)
    u.GetClassNameW(hwnd, cls, 128)
    if cls.value in SHELL_CLASSES:
        return False

    class MONITORINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                    ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]

    mi = MONITORINFO()
    mi.cbSize = ctypes.sizeof(MONITORINFO)
    if not u.GetMonitorInfoW(mon, ctypes.byref(mi)):
        return False
    if target is not None:
        if mon != target:          # tam ekran pencere baska monitorde: adayi etkilemez
            return False
    elif not (mi.dwFlags & 1):     # 1 = ana ekran
        return False
    r = wintypes.RECT()
    u.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(r))
    m = mi.rcMonitor
    return r.left <= m.left and r.top <= m.top and r.right >= m.right and r.bottom >= m.bottom


class GameMode(QObject):
    changed = pyqtSignal(bool, str)  # etkin mi, neden: "manual" | "auto" | ""

    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.manual = False
        self.auto = False
        self.missed = 0
        self._t = QTimer(self, interval=1200, timeout=self._poll)
        if IS_WIN:
            self._t.start()

    @property
    def active(self):
        return self.manual or self.auto

    def reason(self):
        return "manual" if self.manual else ("auto" if self.auto else "")

    def set_manual(self, on):
        was = self.active
        self.manual = bool(on)
        self._emit(was)

    def toggle(self):
        self.set_manual(not self.manual)

    def _poll(self):
        if not SETTINGS.data.get("auto_fullscreen", True):
            if self.auto:
                was = self.active
                self.auto = False
                self._emit(was)
            return
        own = set()
        isl = self.ctx.island
        ih = 0
        if isl is not None:
            ih = int(isl.winId())
            own.add(ih)
        try:
            fs = _fullscreen_on_primary(own, ih)
        except Exception:
            fs = False
        if fs != self.auto:
            was = self.active
            self.auto = fs
            self._emit(was)

    def _emit(self, was):
        if was != self.active:
            self.changed.emit(self.active, self.reason())

    def note_missed(self):
        self.missed += 1

    def take_missed(self):
        n, self.missed = self.missed, 0
        return n
