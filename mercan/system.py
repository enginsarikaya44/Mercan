"""Windows sistem yardimcilari: ses, parlaklik, pil, medya tuslari, kisayol, acma.

Her islev Windows disinda ya da kutuphane eksikse sessizce bos doner,
boylece uygulama cokmeden calisir.
"""
import ctypes
import os
import subprocess
import threading
import webbrowser
from pathlib import Path

from PyQt6.QtCore import QAbstractNativeEventFilter, QUrl
from PyQt6.QtGui import QDesktopServices

from .config import IS_WIN, sys_exe

CREATE_NO_WINDOW = 0x08000000

# ---------------------------------------------------------------- acma

def open_target(target: str):
    """Dosya, klasor, ms-settings: URI'si, shell:AppsFolder ya da web adresi ac."""
    try:
        if target.startswith(("http://", "https://")):
            webbrowser.open(target)
        elif target.startswith("shell:AppsFolder"):
            subprocess.Popen([sys_exe("explorer.exe"), target], creationflags=CREATE_NO_WINDOW if IS_WIN else 0)
        elif IS_WIN:
            os.startfile(target)  # noqa: S606 - kullanicinin kendi sectigi hedef
        else:
            if "://" in target or target.endswith(":") or ":" in target.split("/")[0]:
                QDesktopServices.openUrl(QUrl(target))
            else:
                QDesktopServices.openUrl(QUrl.fromLocalFile(target))
    except Exception:
        pass


def reveal_in_folder(path: str):
    if IS_WIN:
        subprocess.Popen([sys_exe("explorer.exe"), "/select,", os.path.normpath(path)])
    else:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(path).parent)))


def lock_workstation():
    if IS_WIN:
        ctypes.windll.user32.LockWorkStation()


# ---------------------------------------------------------------- medya tuslari

VK_MEDIA_NEXT = 0xB0
VK_MEDIA_PREV = 0xB1
VK_MEDIA_PLAY_PAUSE = 0xB3
VK_VOLUME_MUTE = 0xAD


def press_key(vk):
    if not IS_WIN:
        return
    u = ctypes.windll.user32
    u.keybd_event(vk, 0, 0, 0)
    u.keybd_event(vk, 0, 2, 0)


# ---------------------------------------------------------------- ses (pycaw)

_endpoint = None


def _get_endpoint(refresh=False):
    global _endpoint
    if _endpoint is not None and not refresh:
        return _endpoint
    if not IS_WIN:
        return None
    try:
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
        dev = AudioUtilities.GetSpeakers()
        ev = getattr(dev, "EndpointVolume", None)  # pycaw >= 20240210
        if ev is None:
            from comtypes import CLSCTX_ALL
            iface = dev.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            ev = ctypes.cast(iface, ctypes.POINTER(IAudioEndpointVolume))
        _endpoint = ev
    except Exception:
        _endpoint = None
    return _endpoint


def _with_endpoint(fn, default=None):
    for refresh in (False, True):
        ev = _get_endpoint(refresh)
        if ev is None:
            return default
        try:
            return fn(ev)
        except Exception:
            continue
    return default


def get_volume():
    """0-100 arasi, yoksa None."""
    v = _with_endpoint(lambda e: e.GetMasterVolumeLevelScalar())
    return None if v is None else round(v * 100)


def set_volume(pct):
    _with_endpoint(lambda e: e.SetMasterVolumeLevelScalar(max(0, min(100, pct)) / 100.0, None))


def get_mute():
    return bool(_with_endpoint(lambda e: e.GetMute(), False))


def set_mute(m):
    r = _with_endpoint(lambda e: e.SetMute(1 if m else 0, None), "fail")
    if r == "fail":
        press_key(VK_VOLUME_MUTE)


# ---------------------------------------------------------------- parlaklik

def _com_init():
    """WMI arka plan is parcaciginda calissin diye."""
    try:
        import pythoncom
        pythoncom.CoInitialize()
    except Exception:
        pass


def get_brightness():
    _com_init()
    try:
        import screen_brightness_control as sbc
        v = sbc.get_brightness(display=0)
        return int(v[0] if isinstance(v, list) else v)
    except Exception:
        return None


_bright_lock = threading.Lock()


def set_brightness_async(pct):
    def run():
        if not _bright_lock.acquire(blocking=False):
            return
        _com_init()
        try:
            import screen_brightness_control as sbc
            sbc.set_brightness(int(pct), display=0)
        except Exception:
            pass
        finally:
            _bright_lock.release()
    threading.Thread(target=run, daemon=True).start()


# ---------------------------------------------------------------- pil

class _SPS(ctypes.Structure):
    _fields_ = [("ACLineStatus", ctypes.c_byte), ("BatteryFlag", ctypes.c_byte),
                ("BatteryLifePercent", ctypes.c_byte), ("SystemStatusFlag", ctypes.c_byte),
                ("BatteryLifeTime", ctypes.c_ulong), ("BatteryFullLifeTime", ctypes.c_ulong)]


def battery():
    """(yuzde, sarj_oluyor) ya da pil yoksa None."""
    if not IS_WIN:
        return None
    s = _SPS()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s)):
        return None
    pct = s.BatteryLifePercent & 0xFF
    flag = s.BatteryFlag & 0xFF
    if pct == 255 or flag & 128:  # bilinmiyor / pil yok
        return None
    return pct, s.ACLineStatus == 1


# ---------------------------------------------------------------- genel kisayol

WM_HOTKEY = 0x0312
MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_NOREPEAT = 0x1, 0x2, 0x4, 0x4000
VK_SPACE = 0x20


class HotkeyFilter(QAbstractNativeEventFilter):
    """RegisterHotKey ile gelen WM_HOTKEY mesajlarini yakalar."""

    def __init__(self):
        super().__init__()
        self.callbacks = {}
        self._next = 1

    def register(self, hwnd, mods, vk, callback):
        if not IS_WIN:
            return False
        hid = self._next
        ok = ctypes.windll.user32.RegisterHotKey(ctypes.c_void_p(hwnd), hid, mods | MOD_NOREPEAT, vk)
        if ok:
            self.callbacks[hid] = callback
            self._next += 1
        return bool(ok)

    def nativeEventFilter(self, event_type, message):
        try:
            if bytes(event_type) in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
                from ctypes import wintypes
                msg = wintypes.MSG.from_address(int(message))
                if msg.message == WM_HOTKEY and msg.wParam in self.callbacks:
                    self.callbacks[msg.wParam]()
                    return True, 0
        except Exception:
            pass
        return False, 0


VK_S = 0x53


def register_capture_hotkey(flt, hwnd, callback):
    """Ctrl+Alt+S, alinmissa Alt+Shift+S."""
    if flt.register(hwnd, MOD_CONTROL | MOD_ALT, VK_S, callback):
        return "Ctrl+Alt+S"
    if flt.register(hwnd, MOD_ALT | MOD_SHIFT, VK_S, callback):
        return "Alt+Shift+S"
    return None


VK_G = 0x47


def register_game_hotkey(flt, hwnd, callback):
    if flt.register(hwnd, MOD_CONTROL | MOD_ALT, VK_G, callback):
        return "Ctrl+Alt+G"
    if flt.register(hwnd, MOD_ALT | MOD_SHIFT, VK_G, callback):
        return "Alt+Shift+G"
    return None


def register_ai_hotkey(flt, hwnd, callback):
    """Adadan sor: Ctrl+Alt+A, alinmissa Alt+Shift+A."""
    vk_a = 0x41
    if flt.register(hwnd, MOD_CONTROL | MOD_ALT, vk_a, callback):
        return "Ctrl+Alt+A"
    if flt.register(hwnd, MOD_ALT | MOD_SHIFT, vk_a, callback):
        return "Alt+Shift+A"
    return None


def register_search_hotkey(flt, hwnd, callback):
    """Alt+Space dener, alinmissa Ctrl+Alt+Space. Kullanilan kisayolu dondurur."""
    if flt.register(hwnd, MOD_ALT, VK_SPACE, callback):
        return "Alt+Space"
    if flt.register(hwnd, MOD_CONTROL | MOD_ALT, VK_SPACE, callback):
        return "Ctrl+Alt+Space"
    return None
