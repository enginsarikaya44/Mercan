"""Ayarlar, veri klasoru ve kalici JSON depolari."""
import json
import os
import sys
from pathlib import Path

APP_NAME = "Mercan"
IS_WIN = sys.platform == "win32"


def sys_exe(name):
    """Windows sistem programinin tam yolu (calisma klasorundeki ayni adli bir dosya calismasin)."""
    if not IS_WIN:
        return name
    root = os.environ.get("SystemRoot", r"C:\Windows")
    sub_ = {"powershell.exe": r"System32\WindowsPowerShell\v1.0\powershell.exe",
            "explorer.exe": "explorer.exe"}.get(name.lower(), "System32\\" + name)
    path = os.path.join(root, sub_)
    return path if os.path.exists(path) else name


def harden_process():
    """DLL ve program aramasinda calisma klasorunu devre disi birak."""
    if not IS_WIN:
        return
    os.environ["NoDefaultCurrentDirectoryInExePath"] = "1"
    try:
        import ctypes
        ctypes.windll.kernel32.SetDllDirectoryW("")
    except Exception:
        pass


def _data_dir() -> Path:
    base = Path(os.environ.get("APPDATA") or str(Path.home() / ".config"))
    p = base / APP_NAME
    if not p.exists():
        # Coralline / PixaAda olarak kaydedilmis ayar ve notlari tasi
        for old in ("Coralline", "PixaAda"):
            if (base / old).is_dir():
                import shutil
                try:
                    shutil.copytree(base / old, p)
                except Exception:
                    pass
                break
    p.mkdir(parents=True, exist_ok=True)
    return p


DATA_DIR = _data_dir()
CLIP_IMG_DIR = DATA_DIR / "clipboard_images"
CLIP_IMG_DIR.mkdir(exist_ok=True)


class JsonStore:
    """Kucuk bir JSON dosyasi. Okuma hatasinda varsayilana doner."""

    def __init__(self, name, default):
        self.path = DATA_DIR / name
        self.default = default
        self.data = self._load()

    def _load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(self.default, dict) and isinstance(data, dict):
                merged = dict(self.default)
                merged.update(data)
                return merged
            return data
        except Exception:
            return json.loads(json.dumps(self.default))

    def save(self):
        tmp = self.path.with_suffix(".tmp")
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=1)
            os.replace(tmp, self.path)
        except Exception:
            pass


SETTINGS = JsonStore("settings.json", {
    "lang": "tr",
    "autostart": False,
    "hover_delay": 150,
    "collapse_delay": 450,
    "last_tab": "music",
})


def set_autostart(enabled: bool):
    """Windows acilisinda baslatma (HKCU Run anahtari)."""
    if not IS_WIN:
        return False
    import winreg
    key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as k:
            if enabled:
                if getattr(sys, "frozen", False):
                    cmd = f'"{sys.executable}"'
                else:
                    exe = Path(sys.executable)
                    pyw = exe.with_name("pythonw.exe")
                    if pyw.exists():
                        exe = pyw
                    main = Path(__file__).resolve().parent.parent / "main.py"
                    cmd = f'"{exe}" "{main}"'
                winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(k, APP_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False


# Panel olcegi uygulama acilirken QT_SCALE_FACTOR ile uygulanir (canli degistirilemez).
APPLIED_PANEL_SCALE = 1.0


def apply_panel_scale_env():
    """QApplication olusturulmadan once cagrilir."""
    global APPLIED_PANEL_SCALE
    v = max(80, min(150, int(SETTINGS.data.get("panel_scale", 100))))
    APPLIED_PANEL_SCALE = v / 100
    if v != 100:
        os.environ["QT_SCALE_FACTOR"] = str(APPLIED_PANEL_SCALE)
    else:
        os.environ.pop("QT_SCALE_FACTOR", None)


def restart_app():
    """Mercan'i kapatip yeniden baslatir (yeni kopya eskisinin kapanmasini bekler)."""
    from PyQt6.QtCore import QProcess
    from PyQt6.QtWidgets import QApplication
    if getattr(sys, "frozen", False):
        prog, args = sys.executable, ["--restart"]
    else:
        exe = Path(sys.executable)
        pyw = exe.with_name("pythonw.exe")
        prog = str(pyw if pyw.exists() else exe)
        args = [str(Path(__file__).resolve().parent.parent / "main.py"), "--restart"]
    QProcess.startDetached(prog, args)
    QApplication.quit()


# ---------------------------------------------------------------- gizli degerler (API anahtari)
def protect(text: str) -> str:
    """Windows'ta DPAPI ile yalnizca bu kullanicinin cozebilecegi sekilde sifreler."""
    import base64
    raw = text.encode("utf-8")
    if IS_WIN:
        try:
            import ctypes
            from ctypes import wintypes

            class BLOB(ctypes.Structure):
                _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]
            buf = ctypes.create_string_buffer(raw, len(raw))
            src, out = BLOB(len(raw), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), BLOB()
            if ctypes.windll.crypt32.CryptProtectData(ctypes.byref(src), "Mercan", None, None, None, 0x1,
                                                      ctypes.byref(out)):
                try:
                    return "dpapi:" + base64.b64encode(ctypes.string_at(out.pbData, out.cbData)).decode()
                finally:
                    ctypes.windll.kernel32.LocalFree(out.pbData)
        except Exception:
            pass
    return "b64:" + base64.b64encode(raw).decode()


def unprotect(value: str) -> str:
    import base64
    try:
        kind, data = value.split(":", 1)
        raw = base64.b64decode(data)
    except Exception:
        return ""
    if kind == "b64":
        return raw.decode("utf-8", "ignore")
    if kind == "dpapi" and IS_WIN:
        try:
            import ctypes
            from ctypes import wintypes

            class BLOB(ctypes.Structure):
                _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]
            buf = ctypes.create_string_buffer(raw, len(raw))
            src, out = BLOB(len(raw), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), BLOB()
            if ctypes.windll.crypt32.CryptUnprotectData(ctypes.byref(src), None, None, None, None, 0x1,
                                                        ctypes.byref(out)):
                try:
                    return ctypes.string_at(out.pbData, out.cbData).decode("utf-8", "ignore")
                finally:
                    ctypes.windll.kernel32.LocalFree(out.pbData)
        except Exception:
            pass
    return ""
