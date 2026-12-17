"""Windows kabugundan dosya / klasor / uygulama simgeleri.

Arama sonuclarinda her uygulamanin, dosyanin ve klasorun kendi simgesi gosterilir.
- Simgeler arka planda tek bir is parcaciginda alinir (yavas bir ag surucusu arayuzu dondurmaz).
- Sonuclar bellekte tutulur. Normal dosyalar uzantiya gore, .exe/.lnk/.ico ve
  uygulamalar ise kendi yollarina gore onbellege alinir.
- "shell:AppsFolder\\..." hedefleri (Store uygulamalari dahil) de desteklenir.
"""
import ctypes
import os
import queue
import threading

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtGui import QIcon, QImage, QPixmap

from .config import IS_WIN

# Her dosyanin kendine ait simgesi olan uzantilar
OWN_ICON_EXT = {".exe", ".lnk", ".ico", ".url", ".appref-ms", ".msc", ".cpl", ".scr"}
SIZE = 32


def cache_key(target, kind):
    if kind in ("app", "folder"):
        return target.lower()
    ext = os.path.splitext(target)[1].lower()
    if ext in OWN_ICON_EXT or not ext:
        return target.lower()
    return "ext:" + ext


# ---------------------------------------------------------------- Win32
if IS_WIN:
    from ctypes import wintypes

    class SHFILEINFOW(ctypes.Structure):
        _fields_ = [("hIcon", wintypes.HICON), ("iIcon", ctypes.c_int), ("dwAttributes", wintypes.DWORD),
                    ("szDisplayName", wintypes.WCHAR * 260), ("szTypeName", wintypes.WCHAR * 80)]

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                    ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD),
                    ("biCompression", wintypes.DWORD), ("biSizeImage", wintypes.DWORD),
                    ("biXPelsPerMeter", wintypes.LONG), ("biYPelsPerMeter", wintypes.LONG),
                    ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]

    _shell32 = ctypes.windll.shell32
    _user32 = ctypes.windll.user32
    _gdi32 = ctypes.windll.gdi32
    _ole32 = ctypes.windll.ole32

    _shell32.SHGetFileInfoW.restype = ctypes.c_size_t
    _shell32.SHGetFileInfoW.argtypes = [ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(SHFILEINFOW),
                                        wintypes.UINT, wintypes.UINT]
    _shell32.SHParseDisplayName.argtypes = [wintypes.LPCWSTR, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p),
                                            wintypes.ULONG, ctypes.POINTER(wintypes.ULONG)]
    _gdi32.CreateDIBSection.restype = wintypes.HBITMAP
    _gdi32.CreateDIBSection.argtypes = [wintypes.HDC, ctypes.c_void_p, wintypes.UINT,
                                        ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD]
    _gdi32.CreateCompatibleDC.restype = wintypes.HDC
    _gdi32.SelectObject.restype = wintypes.HGDIOBJ
    _gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
    _gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
    _gdi32.DeleteDC.argtypes = [wintypes.HDC]
    _user32.DrawIconEx.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.HICON, ctypes.c_int,
                                   ctypes.c_int, wintypes.UINT, wintypes.HBRUSH, wintypes.UINT]
    _user32.DestroyIcon.argtypes = [wintypes.HICON]
    _ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]

    SHGFI_ICON, SHGFI_LARGEICON, SHGFI_PIDL, SHGFI_USEFILEATTRIBUTES = 0x100, 0x0, 0x8, 0x10
    FILE_ATTRIBUTE_NORMAL = 0x80

    def _hicon_to_image(hicon, size=SIZE):
        """HICON -> saydam arka planli QImage (32 bit DIB'e cizerek)."""
        bmi = BITMAPINFOHEADER()
        bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bmi.biWidth, bmi.biHeight = size, -size     # ustten asagi
        bmi.biPlanes, bmi.biBitCount = 1, 32
        bits = ctypes.c_void_p()
        hdc = _gdi32.CreateCompatibleDC(None)
        hbmp = _gdi32.CreateDIBSection(hdc, ctypes.byref(bmi), 0, ctypes.byref(bits), None, 0)
        if not hbmp or not bits:
            _gdi32.DeleteDC(hdc)
            return None
        old = _gdi32.SelectObject(hdc, hbmp)
        try:
            ctypes.memset(bits, 0, size * size * 4)
            _user32.DrawIconEx(hdc, 0, 0, hicon, size, size, 0, None, 0x3)   # DI_NORMAL
            raw = bytearray(ctypes.string_at(bits, size * size * 4))
        finally:
            _gdi32.SelectObject(hdc, old)
            _gdi32.DeleteObject(hbmp)
            _gdi32.DeleteDC(hdc)
        # Eski tip (alfa kanalsiz) simgeler: cizilen (siyah olmayan) piksellere tam opaklik ver
        if not any(raw[3::4]):
            for i in range(0, len(raw), 4):
                if raw[i] or raw[i + 1] or raw[i + 2]:
                    raw[i + 3] = 255
        img = QImage(bytes(raw), size, size, size * 4, QImage.Format.Format_ARGB32_Premultiplied)
        return img.copy()

    def _shell_icon(target, kind):
        sfi = SHFILEINFOW()
        flags = SHGFI_ICON | SHGFI_LARGEICON
        if target.lower().startswith("shell:"):
            pidl = ctypes.c_void_p()
            if _shell32.SHParseDisplayName(target, None, ctypes.byref(pidl), 0, None) != 0 or not pidl:
                return None
            try:
                ok = _shell32.SHGetFileInfoW(pidl, 0, ctypes.byref(sfi), ctypes.sizeof(sfi), flags | SHGFI_PIDL)
            finally:
                _ole32.CoTaskMemFree(pidl)
        else:
            path = target
            attrs = 0
            if kind == "file" and cache_key(target, kind).startswith("ext:"):
                # Ayni uzantili tum dosyalar ayni simgeyi kullanir: dosyaya dokunmadan uzantidan sor
                flags |= SHGFI_USEFILEATTRIBUTES
                attrs = FILE_ATTRIBUTE_NORMAL
                path = "x" + os.path.splitext(target)[1]
            buf = ctypes.create_unicode_buffer(path)
            ok = _shell32.SHGetFileInfoW(ctypes.cast(buf, ctypes.c_void_p), attrs, ctypes.byref(sfi),
                                         ctypes.sizeof(sfi), flags)
        if not ok or not sfi.hIcon:
            return None
        try:
            return _hicon_to_image(sfi.hIcon)
        finally:
            _user32.DestroyIcon(sfi.hIcon)


# ---------------------------------------------------------------- yukleyici
class ShellIcons(QObject):
    ready = pyqtSignal(str)     # cache_key

    def __init__(self):
        super().__init__()
        self._cache = {}        # key -> QIcon (None = alinamadi)
        self._pending = set()
        self._q = queue.Queue()
        self._lock = threading.Lock()
        self._images = {}       # is parcacigindan gelen QImage'ler (QPixmap yalnizca ana is parcaciginda)
        self.ready.connect(self._to_icon)
        if IS_WIN:
            threading.Thread(target=self._run, daemon=True, name="shell-icons").start()

    def prefetch(self, items):
        """[(target, kind)] simgelerini onceden iste (ilk aramada simgeler hazir olsun)."""
        for target, kind in items:
            self.get(target, kind)

    def get(self, target, kind):
        """Simge hazirsa QIcon, degilse None doner ve arka planda ister (hazir olunca ready yayar)."""
        if not IS_WIN or not target:
            return None
        key = cache_key(target, kind)
        if key in self._cache:
            return self._cache[key]
        with self._lock:
            if key not in self._pending:
                self._pending.add(key)
                self._q.put((key, target, kind))
        return None

    def _to_icon(self, key):
        with self._lock:
            img, target = self._images.pop(key, (None, ""))
            self._pending.discard(key)
        if img is not None and not img.isNull():
            icon = QIcon(QPixmap.fromImage(img))
        else:
            icon = None
            # Yedek: Qt'nin kendi dosya simgesi saglayicisi (yalnizca gercek yollar icin)
            if target and not target.lower().startswith("shell:") and os.path.exists(target):
                try:
                    from PyQt6.QtCore import QFileInfo
                    from PyQt6.QtWidgets import QFileIconProvider
                    ic = QFileIconProvider().icon(QFileInfo(target))
                    icon = ic if not ic.isNull() else None
                except Exception:
                    icon = None
        self._cache[key] = icon
        if len(self._cache) > 3000:            # sinirsiz buyumesin
            for k in list(self._cache)[:1000]:
                self._cache.pop(k, None)

    def _run(self):
        try:
            _ole32.CoInitializeEx(None, 0x2)     # COINIT_APARTMENTTHREADED: kabuk simgeleri icin gerekli
        except Exception:
            pass
        while True:
            key, target, kind = self._q.get()
            img = None
            try:
                img = _shell_icon(target, kind)
            except Exception:
                img = None
            with self._lock:
                self._images[key] = (img, target)
            self.ready.emit(key)
