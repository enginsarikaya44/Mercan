"""CPU, GPU, bellek, disk ve ag kullanimi.

GPU kullanimi Windows'un "GPU Engine" performans sayaclarindan okunur
(Gorev Yoneticisi ile ayni kaynak): her motor turu icin surecler toplanir,
en yuksek motor turu GPU kullanimi kabul edilir. Sayaclar Ingilizce adla
eklenir, boylece Turkce Windows'ta da calisir.
"""
import collections
import shutil
import subprocess
import threading
import time

from PyQt6.QtCore import QObject, QTimer, pyqtSignal

from .config import IS_WIN

HISTORY = 60


class GpuCounter:
    def __init__(self):
        self.ok = False
        self.q = None
        self.engine = None
        self.mem = None
        if not IS_WIN:
            return
        try:
            import win32pdh
            self.pdh = win32pdh
            self.q = win32pdh.OpenQuery()
            add = getattr(win32pdh, "AddEnglishCounter", win32pdh.AddCounter)
            self.engine = add(self.q, r"\GPU Engine(*)\Utilization Percentage")
            try:
                self.mem = add(self.q, r"\GPU Adapter Memory(*)\Dedicated Usage")
            except Exception:
                self.mem = None
            win32pdh.CollectQueryData(self.q)
            self.ok = True
        except Exception:
            self.ok = False

    def read(self):
        """(kullanim_yuzde, kullanilan_vram_bayt) ya da (None, None)."""
        if not self.ok:
            return None, None
        pdh = self.pdh
        try:
            pdh.CollectQueryData(self.q)
            arr = pdh.GetFormattedCounterArray(self.engine, pdh.PDH_FMT_DOUBLE)
            by_type = collections.defaultdict(float)
            for inst, val in arr.items():
                if "engtype_" in inst:
                    et = inst.split("engtype_")[-1]
                    by_type[et] += max(0.0, val)
            usage = min(100.0, max(by_type.values())) if by_type else 0.0
            vram = None
            if self.mem is not None:
                try:
                    m = pdh.GetFormattedCounterArray(self.mem, pdh.PDH_FMT_LARGE)
                    vram = sum(m.values())
                except Exception:
                    vram = None
            return usage, vram
        except Exception:
            return None, None


def _cpu_name():
    if IS_WIN:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
                return " ".join(winreg.QueryValueEx(k, "ProcessorNameString")[0].split())
        except Exception:
            pass
    import platform
    return platform.processor() or "CPU"


def _gpu_name():
    if not IS_WIN:
        return ""
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command",
             "(Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty Name) -join ' / '"],
            capture_output=True, timeout=15, creationflags=0x08000000).stdout
        return out.decode("utf-8", "ignore").strip()
    except Exception:
        return ""


def _nvidia():
    """NVIDIA kartlarda sicaklik ve toplam VRAM (nvidia-smi varsa)."""
    exe = shutil.which("nvidia-smi")
    if not exe:
        return None
    try:
        out = subprocess.run([exe, "--query-gpu=temperature.gpu,memory.used,memory.total",
                              "--format=csv,noheader,nounits"], capture_output=True, timeout=3,
                             creationflags=0x08000000 if IS_WIN else 0).stdout.decode().strip().splitlines()[0]
        temp, used, total = [float(x) for x in out.split(",")]
        return {"temp": temp, "vram_used": used * 1024 * 1024, "vram_total": total * 1024 * 1024}
    except Exception:
        return None


class SystemMonitor(QObject):
    sampled = pyqtSignal(dict)
    _names_ready = pyqtSignal(str, str)

    def __init__(self):
        super().__init__()
        try:
            import psutil
            self.psutil = psutil
            psutil.cpu_percent(None)
        except Exception:
            self.psutil = None
        self.gpu = GpuCounter()
        self.hist = {k: collections.deque([0.0] * HISTORY, maxlen=HISTORY) for k in ("cpu", "gpu", "ram")}
        self.cpu_name = _cpu_name()
        self.gpu_name = ""
        self.last = {}
        self._net = None
        self._nv = None
        self._nv_t = 0
        self._names_ready.connect(self._set_names)
        threading.Thread(target=lambda: self._names_ready.emit(self.cpu_name, _gpu_name()), daemon=True).start()
        self._t = QTimer(self, interval=1000, timeout=self.sample)
        self._t.start()

    def _set_names(self, cpu, gpu):
        self.gpu_name = gpu

    def sample(self):
        ps = self.psutil
        d = {"ts": time.time()}
        if ps:
            d["cpu"] = ps.cpu_percent(None)
            vm = ps.virtual_memory()
            d["ram"] = vm.percent
            d["ram_used"], d["ram_total"] = vm.used, vm.total
            try:
                du = ps.disk_usage("C:\\" if IS_WIN else "/")
                d["disk"], d["disk_used"], d["disk_total"] = du.percent, du.used, du.total
            except Exception:
                pass
            try:
                n = ps.net_io_counters()
                now = time.time()
                if self._net:
                    dt = max(0.001, now - self._net[0])
                    d["up"] = (n.bytes_sent - self._net[1]) / dt
                    d["down"] = (n.bytes_recv - self._net[2]) / dt
                self._net = (now, n.bytes_sent, n.bytes_recv)
            except Exception:
                pass
            try:
                d["uptime"] = time.time() - ps.boot_time()
            except Exception:
                pass
        g, vram = self.gpu.read()
        d["gpu"] = g
        d["vram_used"] = vram
        # nvidia-smi pahali: 5 sn'de bir, yalnizca panel aciksa
        if self.detailed and time.time() - self._nv_t > 5:
            self._nv_t = time.time()
            threading.Thread(target=self._read_nv, daemon=True).start()
        if self._nv:
            d["gpu_temp"] = self._nv.get("temp")
            d["vram_total"] = self._nv.get("vram_total")
            if d["vram_used"] is None:
                d["vram_used"] = self._nv.get("vram_used")
        for k in ("cpu", "gpu", "ram"):
            if d.get(k) is not None:
                self.hist[k].append(d[k])
        self.last = d
        self.sampled.emit(d)

    detailed = False

    def _read_nv(self):
        self._nv = _nvidia()
