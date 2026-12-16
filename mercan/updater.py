"""Otomatik guncelleme: GitHub'daki en son surumu (Releases > Latest) denetler,
yeni bir Mercan-Setup-x.y.z.exe varsa indirip sessizce kurar ve Mercan'i yeniden acar.

Pre-release'ler dikkate alinmaz; GitHub'in "latest" uc noktasi yalnizca normal surumleri dondurur.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

from PyQt6.QtCore import QObject, QTimer, pyqtSignal

from . import __version__
from .config import SETTINGS, IS_WIN

REPO = "enginsarikaya44/Mercan"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASES_PAGE = f"https://github.com/{REPO}/releases/latest"
HEADERS = {"User-Agent": f"Mercan/{__version__}", "Accept": "application/vnd.github+json"}
CHECK_EVERY_H = 6
MAX_API_BYTES = 2 * 1024 * 1024
MAX_SETUP_BYTES = 400 * 1024 * 1024
# Kurulum dosyasi yalnizca GitHub'in kendi adreslerinden indirilir
DOWNLOAD_HOSTS = ("github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com")


def _host_ok(url):
    from urllib.parse import urlparse
    try:
        u = urlparse(url)
    except Exception:
        return False
    return u.scheme == "https" and (u.hostname or "").lower() in DOWNLOAD_HOSTS


class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    """Yonlendirmeler de yalnizca https + GitHub adreslerine izinli."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _host_ok(newurl):
            raise urllib.error.URLError("redirect_blocked")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPENER = urllib.request.build_opener(_SafeRedirect)


def parse_version(v):
    """'v0.7.1' -> (0, 7, 1). Sayi olmayan kisimlar yok sayilir."""
    nums = re.findall(r"\d+", v or "")
    return tuple(int(n) for n in nums[:4]) or (0,)


def is_newer(remote, local=__version__):
    a, b = parse_version(remote), parse_version(local)
    n = max(len(a), len(b))
    return a + (0,) * (n - len(a)) > b + (0,) * (n - len(b))


def installed_mode():
    """Kurulum dosyasiyla kurulmus exe mi (Python'dan calisiyorsa False)."""
    return bool(getattr(sys, "frozen", False)) and IS_WIN


class Updater(QObject):
    status = pyqtSignal(str, object)   # durum kodu, veri: "checking", "none", "available"(info), "error"(msg),
                                       # "downloading"(yuzde), "installing"(None)
    _sig = pyqtSignal(str, object)

    def __init__(self):
        super().__init__()
        self.info = None
        self.state = "idle"
        self._busy = False
        self._sig.connect(self._on)
        self._timer = QTimer(self, interval=CHECK_EVERY_H * 3600 * 1000, timeout=self._auto)
        self._timer.start()
        QTimer.singleShot(45_000, self._auto)

    # ------------------------------------------------------------ denetleme
    def _auto(self):
        if SETTINGS.data.get("auto_update", True):
            self.check(silent=True)

    def check(self, silent=False):
        if self._busy:
            return
        self._busy = True
        self._silent = silent
        self._sig.emit("checking", None)
        threading.Thread(target=self._check_work, daemon=True).start()

    def _check_work(self):
        try:
            req = urllib.request.Request(API, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=15) as r:  # noqa: S310 - sabit GitHub adresi
                data = json.loads(r.read(MAX_API_BYTES).decode("utf-8"))
            tag = data.get("tag_name") or data.get("name") or ""
            if data.get("prerelease") or data.get("draft") or not is_newer(tag):
                self._sig.emit("none", tag)
                return
            asset = None
            for a in data.get("assets", []):
                n = a.get("name", "").lower()
                if n.endswith(".exe") and "setup" in n and _host_ok(a.get("browser_download_url", "")):
                    asset = a
                    break
            # GitHub her dosya icin SHA-256 ozeti verir ("digest": "sha256:..."); indirilen dosya buna uymali
            digest = ""
            if asset and str(asset.get("digest", "")).lower().startswith("sha256:"):
                digest = asset["digest"].split(":", 1)[1].strip().lower()
                if not re.fullmatch(r"[0-9a-f]{64}", digest):
                    digest = ""
            page = data.get("html_url") or RELEASES_PAGE
            if not page.startswith(f"https://github.com/{REPO}/"):
                page = RELEASES_PAGE
            self._sig.emit("available", {
                "version": ".".join(map(str, parse_version(tag))),
                "tag": tag,
                "notes": (data.get("body") or "").strip(),
                "page": page,
                "url": asset.get("browser_download_url") if asset else None,
                "size": asset.get("size") if asset else None,
                "name": asset.get("name") if asset else None,
                "sha256": digest,
            })
        except urllib.error.HTTPError as e:
            msg = "no_release" if e.code == 404 else f"HTTP {e.code}"
            self._sig.emit("error", msg)
        except Exception as e:  # ag yok vb.
            self._sig.emit("error", str(e)[:120])

    # ------------------------------------------------------------ indirme + kurulum
    def install(self):
        info = self.info
        if not info or self._busy:
            return
        if not info.get("url") or not info.get("sha256") or not installed_mode():
            # Python'dan calisiyorsa, kurulum dosyasi ya da dogrulama ozeti yoksa surum sayfasini ac
            from .system import open_target
            open_target(info["page"])
            return
        self._busy = True
        threading.Thread(target=self._download_work, args=(info,), daemon=True).start()

    def _download_work(self, info):
        try:
            if not _host_ok(info.get("url", "")):
                raise RuntimeError("bad_url")
            # Yalnizca bu kullanicinin yazabildigi, her seferinde yeni bir klasor (paylasimli %TEMP% degil)
            folder = tempfile.mkdtemp(prefix="mercan-update-")
            name = re.sub(r"[^A-Za-z0-9._-]", "_", os.path.basename(info.get("name") or ""))
            if not name.lower().endswith(".exe"):
                name = "Mercan-Setup.exe"
            path = os.path.join(folder, name)
            sha = hashlib.sha256()
            req = urllib.request.Request(info["url"], headers={"User-Agent": HEADERS["User-Agent"]})
            with _OPENER.open(req, timeout=30) as r, open(path + ".part", "wb") as f:  # noqa: S310
                total = int(r.headers.get("Content-Length") or info.get("size") or 0)
                done, last = 0, -1
                while True:
                    chunk = r.read(256 * 1024)
                    if not chunk:
                        break
                    f.write(chunk)
                    sha.update(chunk)
                    done += len(chunk)
                    if done > MAX_SETUP_BYTES:
                        raise RuntimeError("download_too_large")
                    pct = int(done * 100 / total) if total else 0
                    if pct != last:
                        last = pct
                        self._sig.emit("downloading", pct)
            if info.get("size") and os.path.getsize(path + ".part") != info["size"]:
                raise RuntimeError("download_incomplete")
            if sha.hexdigest() != info.get("sha256"):
                os.remove(path + ".part")
                raise RuntimeError("checksum_mismatch")
            with open(path + ".part", "rb") as f:
                if f.read(2) != b"MZ":
                    raise RuntimeError("not_an_installer")
            os.replace(path + ".part", path)
            self._sig.emit("installing", path)
        except Exception as e:
            self._sig.emit("error", str(e)[:120])

    def _run_installer(self, path):
        from PyQt6.QtWidgets import QApplication
        # Sessiz kurulum; kurulum bitince Mercan'i yeniden acar (mercan.iss [Run] bolumu)
        flags = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        subprocess.Popen([path, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS"],
                         creationflags=flags, close_fds=True)
        time.sleep(0.3)
        QApplication.quit()

    # ------------------------------------------------------------
    def _on(self, code, data):
        self.state = code
        if code in ("none", "error", "available", "installing"):
            self._busy = code == "installing"
        if code == "available":
            self.info = data
        self.status.emit(code, data)
        if code == "installing":
            QTimer.singleShot(600, lambda: self._run_installer(data))
