"""Dosya donusturme (raftaki dosyalar icin).

- Gorseller: Pillow ile PNG / JPG / WEBP / ICO / BMP, %50 kucultme, birden cok gorseli tek PDF yapma.
- Ses / video: ffmpeg ile (yoksa winget ile kurulabilir).
- Office belgeleri: Word / PowerPoint / Excel yukluyse PDF'e (COM ile).
Ciktilar kaynak dosyanin yanina yazilir; ayni ad varsa " (2)" eklenir.
"""
import glob
import os
import shutil
import subprocess
import threading
from pathlib import Path

from PyQt6.QtCore import QObject, pyqtSignal

from .config import IS_WIN, sys_exe

IMAGE = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff", ".ico", ".heic"}
AUDIO = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".wma"}
VIDEO = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".wmv", ".m4v", ".flv"}
WORD = {".docx", ".doc", ".rtf", ".odt", ".txt"}
SLIDES = {".pptx", ".ppt", ".odp"}
SHEETS = {".xlsx", ".xls", ".ods", ".csv"}
NOWIN = 0x08000000 if IS_WIN else 0


def kind_of(path):
    e = Path(path).suffix.lower()
    for k, s in (("image", IMAGE), ("audio", AUDIO), ("video", VIDEO), ("word", WORD), ("slides", SLIDES),
                 ("sheet", SHEETS)):
        if e in s:
            return k
    return None


def find_ffmpeg():
    p = shutil.which("ffmpeg")
    if p:
        return p
    if IS_WIN:
        la = os.environ.get("LOCALAPPDATA", "")
        for pat in (os.path.join(la, "Microsoft", "WinGet", "Links", "ffmpeg.exe"),
                    os.path.join(la, "Microsoft", "WinGet", "Packages", "Gyan.FFmpeg*", "*", "bin", "ffmpeg.exe"),
                    r"C:\ffmpeg\bin\ffmpeg.exe"):
            hits = glob.glob(pat)
            if hits:
                return hits[0]
    return None


def install_ffmpeg():
    """winget ile ffmpeg kurar (gorunur pencerede, kullanici onaylar)."""
    if IS_WIN:
        subprocess.Popen([sys_exe("cmd.exe"), "/c", "start", "FFmpeg", sys_exe("cmd.exe"), "/k",
                          "winget install -e --id Gyan.FFmpeg --accept-package-agreements --accept-source-agreements"
                          " && echo. && echo Bitti, bu pencereyi kapatabilirsin."])


def options_for(paths):
    """Secili dosyalar icin donusturme secenekleri: [(anahtar, etiket_anahtari)]."""
    kinds = {kind_of(p) for p in paths}
    if len(kinds) != 1 or None in kinds:
        return []
    k = kinds.pop()
    if k == "image":
        opts = [("img:png", "PNG"), ("img:jpg", "JPG"), ("img:webp", "WEBP"), ("img:ico", "ICO"),
                ("img:bmp", "BMP"), ("img:half", "conv.half")]
        if len(paths) > 1:
            opts.append(("img:pdf", "conv.merge_pdf"))
        else:
            opts.append(("img:pdf", "PDF"))
        return opts
    if k == "audio":
        return [("ff:mp3", "MP3"), ("ff:wav", "WAV"), ("ff:m4a", "M4A"), ("ff:ogg", "OGG")]
    if k == "video":
        return [("ff:mp4", "MP4"), ("ff:small", "conv.small_video"), ("ff:gif", "GIF"), ("ff:mp3a", "conv.audio_only")]
    if k in ("word", "slides", "sheet"):
        return [("office:pdf", "PDF")]
    return []


def _unique(path: Path):
    if not path.exists():
        return path
    i = 2
    while True:
        cand = path.with_name(f"{path.stem} ({i}){path.suffix}")
        if not cand.exists():
            return cand
        i += 1


class FileConverter(QObject):
    progress = pyqtSignal(str)          # durum metni anahtari
    finished = pyqtSignal(list, list)   # olusan dosyalar, hatalar
    _done = pyqtSignal(list, list)

    def __init__(self):
        super().__init__()
        self.busy = False
        self._done.connect(self._finish)

    def _finish(self, out, errs):
        self.busy = False
        self.finished.emit(out, errs)

    def run(self, op, paths):
        if self.busy:
            return False
        self.busy = True
        threading.Thread(target=self._work, args=(op, list(paths)), daemon=True).start()
        return True

    def _work(self, op, paths):
        out, errs = [], []
        try:
            fam, arg = op.split(":", 1)
            if fam == "img" and arg == "pdf":
                out.append(str(self._images_to_pdf(paths)))
            else:
                for p in paths:
                    try:
                        if fam == "img":
                            out.append(str(self._image(p, arg)))
                        elif fam == "ff":
                            out.append(str(self._ffmpeg(p, arg)))
                        elif fam == "office":
                            out.append(str(self._office_pdf(p)))
                    except Exception as e:
                        errs.append(f"{Path(p).name}: {str(e)[:160]}")
        except Exception as e:
            errs.append(str(e)[:200])
        self._done.emit(out, errs)

    # ------------------------------------------------------------ gorsel
    def _open_image(self, p):
        from PIL import Image
        im = Image.open(p)
        im.load()
        return im

    def _image(self, p, fmt):
        from PIL import Image
        src = Path(p)
        im = self._open_image(p)
        if fmt == "half":
            im = im.resize((max(1, im.width // 2), max(1, im.height // 2)), Image.LANCZOS)
            dst = _unique(src.with_name(f"{src.stem}_kucuk{src.suffix if src.suffix.lower() != '.heic' else '.jpg'}"))
            fmt = dst.suffix.lower().lstrip(".")
        else:
            dst = _unique(src.with_suffix("." + fmt))
        pil_fmt = {"jpg": "JPEG", "jpeg": "JPEG", "png": "PNG", "webp": "WEBP", "ico": "ICO", "bmp": "BMP",
                   "gif": "GIF", "tif": "TIFF", "tiff": "TIFF"}.get(fmt, fmt.upper())
        if pil_fmt in ("JPEG", "BMP") and im.mode in ("RGBA", "LA", "P"):
            bg = Image.new("RGB", im.size, (255, 255, 255))
            im = im.convert("RGBA")
            bg.paste(im, mask=im.split()[-1])
            im = bg
        kw = {}
        if pil_fmt == "JPEG":
            kw = {"quality": 90, "optimize": True}
        elif pil_fmt == "WEBP":
            kw = {"quality": 88}
        elif pil_fmt == "ICO":
            kw = {"sizes": [(s, s) for s in (16, 24, 32, 48, 64, 128, 256) if s <= max(im.size)]}
        im.save(dst, pil_fmt, **kw)
        return dst

    def _images_to_pdf(self, paths):
        from PIL import Image
        pages = []
        for p in paths:
            im = self._open_image(p)
            if im.mode != "RGB":
                bg = Image.new("RGB", im.size, (255, 255, 255))
                im = im.convert("RGBA")
                bg.paste(im, mask=im.split()[-1])
                im = bg
            pages.append(im)
        first = Path(paths[0])
        name = first.stem if len(paths) == 1 else f"{first.stem}_ve_{len(paths) - 1}_gorsel"
        dst = _unique(first.with_name(name + ".pdf"))
        pages[0].save(dst, "PDF", save_all=True, append_images=pages[1:], resolution=150)
        return dst

    # ------------------------------------------------------------ ses / video
    def _ffmpeg(self, p, arg):
        ff = find_ffmpeg()
        if not ff:
            raise RuntimeError("ffmpeg_missing")
        src = Path(p)
        if arg == "mp4":
            dst, args = src.with_suffix(".mp4"), ["-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
                                                  "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart"]
        elif arg == "small":
            dst = src.with_name(src.stem + "_kucuk.mp4")
            args = ["-vf", "scale='min(1280,iw)':-2", "-c:v", "libx264", "-preset", "veryfast", "-crf", "28",
                    "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart"]
        elif arg == "gif":
            dst = src.with_suffix(".gif")
            args = ["-vf", "fps=12,scale='min(640,iw)':-1:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse",
                    "-loop", "0"]
        elif arg in ("mp3", "mp3a"):
            dst, args = src.with_suffix(".mp3"), ["-vn", "-c:a", "libmp3lame", "-q:a", "2"]
        elif arg == "wav":
            dst, args = src.with_suffix(".wav"), ["-vn", "-c:a", "pcm_s16le"]
        elif arg == "m4a":
            dst, args = src.with_suffix(".m4a"), ["-vn", "-c:a", "aac", "-b:a", "192k"]
        elif arg == "ogg":
            dst, args = src.with_suffix(".ogg"), ["-vn", "-c:a", "libvorbis", "-q:a", "5"]
        else:
            raise RuntimeError(arg)
        dst = _unique(dst)
        r = subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-i", str(src), *args, str(dst)],
                           capture_output=True, creationflags=NOWIN)
        if r.returncode != 0:
            raise RuntimeError(r.stderr.decode("utf-8", "ignore").strip().splitlines()[-1:] or "ffmpeg")
        return dst

    # ------------------------------------------------------------ office
    def _office_pdf(self, p):
        if not IS_WIN:
            raise RuntimeError("windows_only")
        import pythoncom
        import win32com.client
        pythoncom.CoInitialize()
        src = Path(p).resolve()
        dst = _unique(src.with_suffix(".pdf"))
        k = kind_of(p)
        try:
            if k == "word":
                app = win32com.client.DispatchEx("Word.Application")
                app.Visible = False
                app.DisplayAlerts = 0
                app.AutomationSecurity = 3          # msoAutomationSecurityForceDisable: makro calismaz
                try:
                    doc = app.Documents.Open(str(src), ConfirmConversions=False, ReadOnly=True,
                                             AddToRecentFiles=False, Visible=False)
                    doc.ExportAsFixedFormat(str(dst), 17)
                    doc.Close(False)
                finally:
                    app.Quit()
            elif k == "slides":
                app = win32com.client.DispatchEx("PowerPoint.Application")
                app.AutomationSecurity = 3
                try:
                    pres = app.Presentations.Open(str(src), True, False, False)
                    pres.SaveAs(str(dst), 32)
                    pres.Close()
                finally:
                    app.Quit()
            elif k == "sheet":
                app = win32com.client.DispatchEx("Excel.Application")
                app.Visible = False
                app.DisplayAlerts = False
                app.AutomationSecurity = 3
                app.AskToUpdateLinks = False
                try:
                    wb = app.Workbooks.Open(str(src), UpdateLinks=0, ReadOnly=True)
                    wb.ExportAsFixedFormat(0, str(dst))
                    wb.Close(False)
                finally:
                    app.Quit()
        except Exception as e:
            if "Invalid class string" in str(e) or "-2147221005" in str(e):
                raise RuntimeError("office_missing") from None
            raise
        finally:
            pythoncom.CoUninitialize()
        return dst
