"""Uygulama, Windows ayari ve dosya dizini + hesap makinesi."""
import ast
import math
import json
import operator
import os
import subprocess
import threading
from pathlib import Path

from .config import IS_WIN, sys_exe
from .i18n import lang

# (Turkce, Ingilizce, URI)
SETTINGS_PAGES = [
    ("Ekran", "Display", "ms-settings:display"),
    ("Ses", "Sound", "ms-settings:sound"),
    ("Bildirimler", "Notifications", "ms-settings:notifications"),
    ("Güç ve pil", "Power & battery", "ms-settings:powersleep"),
    ("Depolama", "Storage", "ms-settings:storagesense"),
    ("Bluetooth ve cihazlar", "Bluetooth & devices", "ms-settings:bluetooth"),
    ("Wi-Fi", "Wi-Fi", "ms-settings:network-wifi"),
    ("Ağ ve İnternet", "Network & internet", "ms-settings:network"),
    ("VPN", "VPN", "ms-settings:network-vpn"),
    ("Kişiselleştirme", "Personalization", "ms-settings:personalization"),
    ("Arka plan / Duvar kağıdı", "Background / Wallpaper", "ms-settings:personalization-background"),
    ("Renkler / Karanlık mod", "Colors / Dark mode", "ms-settings:colors"),
    ("Görev çubuğu", "Taskbar", "ms-settings:taskbar"),
    ("Uygulamalar", "Apps", "ms-settings:appsfeatures"),
    ("Varsayılan uygulamalar", "Default apps", "ms-settings:defaultapps"),
    ("Başlangıç uygulamaları", "Startup apps", "ms-settings:startupapps"),
    ("Hesaplar", "Accounts", "ms-settings:yourinfo"),
    ("Tarih ve saat", "Date & time", "ms-settings:dateandtime"),
    ("Dil ve bölge", "Language & region", "ms-settings:regionlanguage"),
    ("Klavye", "Keyboard", "ms-settings:typing"),
    ("Fare", "Mouse", "ms-settings:mousetouchpad"),
    ("Yazıcılar", "Printers", "ms-settings:printers"),
    ("Oyun", "Gaming", "ms-settings:gaming-gamebar"),
    ("Erişilebilirlik", "Accessibility", "ms-settings:easeofaccess"),
    ("Gizlilik ve güvenlik", "Privacy & security", "ms-settings:privacy"),
    ("Windows Güvenliği", "Windows Security", "windowsdefender:"),
    ("Windows Update", "Windows Update", "ms-settings:windowsupdate"),
    ("Gece ışığı", "Night light", "ms-settings:nightlight"),
    ("Odaklanma / Rahatsız etme", "Focus / Do not disturb", "ms-settings:quiethours"),
    ("Pano ayarları", "Clipboard settings", "ms-settings:clipboard"),
    ("Hakkında / Sistem bilgisi", "About / System info", "ms-settings:about"),
    ("Denetim Masası", "Control Panel", "control"),
]

FILE_ROOTS = ["Desktop", "Documents", "Downloads", "Pictures", "Music", "Videos"]
SKIP_DIRS = {"node_modules", ".git", "__pycache__", "venv", ".venv", "AppData", "$RECYCLE.BIN"}
MAX_FILES = 6000


class SearchIndex:
    def __init__(self):
        self.entries = []  # dict(name, kind, target, low)
        self.ready = False
        # Acilisi yavaslatmasin: dizin birkac saniye sonra arka planda olusturulur
        t = threading.Timer(4.0, self._build)
        t.daemon = True
        t.name = "search-index"
        t.start()

    # ------------------------------------------------------------ olusturma
    def _build(self):
        out = []
        idx = 0 if lang() == "tr" else 1
        for tr, en, uri in SETTINGS_PAGES:
            name = (tr, en)[idx]
            other = (en, tr)[idx]
            out.append({"name": name, "kind": "setting", "target": uri, "low": f"{name} {other}".lower()})
        apps = self._apps()
        out.extend(apps)
        self.entries = list(out)  # ayarlar + uygulamalar hemen kullanilabilir
        out.extend(self._files())
        self.entries = out
        self.ready = True

    def _apps(self):
        seen = {}
        if IS_WIN:
            try:
                raw = subprocess.run(
                    [sys_exe("powershell.exe"), "-NoProfile", "-NonInteractive", "-Command",
                     "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-StartApps | ConvertTo-Json -Compress"],
                    capture_output=True, timeout=25, creationflags=0x08000000).stdout
                data = json.loads(raw.decode("utf-8", "ignore") or "[]")
                if isinstance(data, dict):
                    data = [data]
                for a in data:
                    name, appid = a.get("Name"), a.get("AppID")
                    if name and appid and not _junk(name):
                        seen[name.lower()] = {"name": name, "kind": "app",
                                              "target": "shell:AppsFolder\\" + appid, "low": name.lower()}
            except Exception:
                pass
            for base in (os.environ.get("ProgramData", ""), os.environ.get("APPDATA", "")):
                root = Path(base) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
                if not root.exists():
                    continue
                for p in root.rglob("*.lnk"):
                    name = p.stem
                    if name.lower() not in seen and not _junk(name):
                        seen[name.lower()] = {"name": name, "kind": "app", "target": str(p), "low": name.lower()}
        return list(seen.values())

    def _files(self):
        out = []
        home = Path.home()
        for r in FILE_ROOTS:
            root = home / r
            if not root.exists():
                continue
            for dirpath, dirnames, filenames in os.walk(root):
                depth = len(Path(dirpath).relative_to(root).parts)
                dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in SKIP_DIRS and depth < 3]
                for d in dirnames:
                    out.append({"name": d, "kind": "folder", "target": os.path.join(dirpath, d), "low": d.lower()})
                for f in filenames:
                    if f.startswith((".", "~$")) or f.lower() == "desktop.ini":
                        continue
                    out.append({"name": f, "kind": "file", "target": os.path.join(dirpath, f), "low": f.lower()})
                if len(out) > MAX_FILES:
                    return out
        return out

    # ------------------------------------------------------------ arama
    def query(self, q, limit=8):
        q = q.strip().lower()
        if not q:
            return []
        words = q.split()
        scored = []
        bonus = {"app": 30, "setting": 20, "folder": 5, "file": 0}
        for e in self.entries:
            low = e["low"]
            if not all(w in low for w in words):
                continue
            if low.startswith(q):
                s = 100
            elif any(part.startswith(q) for part in low.replace("-", " ").replace("_", " ").split()):
                s = 75
            else:
                s = 40
            s += bonus.get(e["kind"], 0) - min(len(low), 60) * 0.2
            scored.append((s, e))
        scored.sort(key=lambda x: -x[0])
        return [e for _, e in scored[:limit]]


def _junk(name):
    n = name.lower()
    return any(w in n for w in ("uninstall", "kaldır", "readme", "help", "yardım", "documentation", "website"))


# ------------------------------------------------------------ hesap makinesi
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.Pow: operator.pow, ast.Mod: operator.mod,
        ast.FloorDiv: operator.floordiv, ast.USub: operator.neg, ast.UAdd: operator.pos}


def calc(expr):
    """Guvenli dort islem. Ifade degilse None."""
    e = expr.strip().replace("×", "*").replace("÷", "/").replace("^", "**").replace(",", ".")
    if len(e) > 200:
        return None
    if not e or not any(c.isdigit() for c in e) or not any(c in "+-*/%" for c in e):
        return None
    if any(c.isalpha() for c in e):
        return None
    try:
        node = ast.parse(e, mode="eval").body

        def ev(n):
            if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
                return n.value
            if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
                a, b = ev(n.left), ev(n.right)
                if isinstance(n.op, ast.Pow):
                    # (9**99)**99 gibi devasa sonuclar uygulamayi kilitlemesin
                    if abs(b) > 100 or (abs(a) > 1 and abs(b) * math.log10(abs(a)) > 400):
                        raise ValueError
                v = _OPS[type(n.op)](a, b)
                if isinstance(v, int) and v.bit_length() > 1400:
                    raise ValueError
                return v
            if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
                return _OPS[type(n.op)](ev(n.operand))
            raise ValueError
        v = ev(node)
        if isinstance(v, float):
            if v.is_integer() and abs(v) < 1e15:
                return str(int(v))
            return f"{v:.10g}"
        return str(v)
    except Exception:
        return None
