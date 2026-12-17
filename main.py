"""Mercan - Windows 11 icin Dinamik Ada.  Calistir:  pythonw main.py"""
import sys
import traceback
from datetime import datetime

from PyQt6.QtCore import QTimer
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import QApplication, QSystemTrayIcon, QMenu

from mercan import theme
from mercan.config import (DATA_DIR, IS_WIN, APP_NAME, SETTINGS, set_autostart, apply_panel_scale_env,
                           harden_process)
from mercan.i18n import t

import getpass as _gp
try:
    SERVER_NAME = "Mercan-single-instance-" + "".join(c for c in _gp.getuser() if c.isalnum())[:32]
except Exception:
    SERVER_NAME = "Mercan-single-instance"


def log_exceptions(exc_type, exc, tb):
    try:
        with open(DATA_DIR / "error.log", "a", encoding="utf-8") as f:
            f.write(f"\n[{datetime.now():%Y-%m-%d %H:%M:%S}]\n")
            traceback.print_exception(exc_type, exc, tb, file=f)
    except Exception:
        pass
    sys.__excepthook__(exc_type, exc, tb)


def app_icon():
    from mercan.logo import logo_icon
    return logo_icon()


class Context:
    """Servisleri tek yerde tutar; sayfalar buradan erisir."""

    def __init__(self):
        from mercan.winrt_worker import WinRTWorker
        from mercan.stores import ClipboardStore, ShelfStore, NotesStore, NotificationCenter
        from mercan.search_index import SearchIndex
        from mercan.weather import WeatherService
        from mercan.sysmon import SystemMonitor
        from mercan.capture import Capturer
        from mercan.favicons import FaviconLoader
        self.worker = WinRTWorker()
        self.weather = WeatherService()
        self.sysmon = SystemMonitor()
        self.capture = Capturer(self)
        self.favicons = FaviconLoader()
        from mercan.updater import Updater
        self.updater = Updater()
        from mercan.lyrics import LyricsService
        from mercan.timer import TimerService
        from mercan.gamemode import GameMode
        self.lyrics = LyricsService()
        self.timer = TimerService()
        self.game = GameMode(self)
        self.game_hotkey = None
        self.current_lyric = ""
        self.on_language = []
        self.clipboard = ClipboardStore()
        self.shelf = ShelfStore()
        self.notes = NotesStore()
        self.notes_center = NotificationCenter()
        self.search = SearchIndex()
        from mercan.shell_icons import ShellIcons
        self.shell_icons = ShellIcons()
        self.island = None
        self.hotkey_name = None
        self.capture_hotkey = None
        self.ai_hotkey = None
        from mercan.tasks import TaskStore
        from mercan.converter import Converter
        from mercan.health import Health
        from mercan.ai_client import AIClient
        from mercan.convert_files import FileConverter
        self.tasks = TaskStore(self.notes_center)
        self.converter = Converter()
        self.health = Health(self.notes_center, self.game)
        self.ai = AIClient()
        self.files = FileConverter()
        self.weather.alert.connect(self.notes_center.notify)


def main():
    sys.excepthook = log_exceptions
    harden_process()
    if IS_WIN:
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Mercan.Island")
        except Exception:
            pass

    apply_panel_scale_env()
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(app_icon())
    app.setFont(theme.ui_font(13))

    # tek kopya: ikinci kopya ilkini acar ve cikar
    if "--restart" in sys.argv:
        # yeniden baslatma: eski kopyanin kapanmasini bekle
        import time
        for _ in range(60):
            probe = QLocalSocket()
            probe.connectToServer(SERVER_NAME)
            if not probe.waitForConnected(100):
                break
            probe.abort()
            time.sleep(0.1)
    sock = QLocalSocket()
    sock.connectToServer(SERVER_NAME)
    if sock.waitForConnected(300):
        sock.write(b"open")
        sock.waitForBytesWritten(300)
        return 0
    QLocalServer.removeServer(SERVER_NAME)
    server = QLocalServer()
    server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
    server.listen(SERVER_NAME)

    from mercan.island import Island
    from mercan.system import (HotkeyFilter, register_search_hotkey, register_capture_hotkey,
                               register_game_hotkey, register_ai_hotkey)
    from mercan.timer import fmt_clock

    ctx = Context()
    island = Island(ctx)
    island.show()

    server.newConnection.connect(lambda: (server.nextPendingConnection(), island.open_panel()))

    hk = HotkeyFilter()
    app.installNativeEventFilter(hk)
    ctx.hotkey_name = register_search_hotkey(hk, int(island.winId()), island.toggle_search)
    ctx.capture_hotkey = register_capture_hotkey(hk, int(island.winId()), ctx.capture.area)
    ctx.game_hotkey = register_game_hotkey(hk, int(island.winId()), ctx.game.toggle)
    ctx.ai_hotkey = register_ai_hotkey(hk, int(island.winId()), island.open_ask)
    ctx.game.changed.connect(island.on_game_mode)
    ctx.timer.finished.connect(lambda sec: ctx.notes_center.notify(t("tab.timer"),
                                                                   t("timer.finished", v=fmt_clock(sec))))

    tray = QSystemTrayIcon(app_icon(), app)
    tray.setToolTip("Mercan")
    menu = QMenu()
    menu.setStyleSheet(theme.STYLE)

    def build_menu():
        menu.clear()
        menu.setStyleSheet(theme.STYLE)
        menu.addAction(t("tray.open"), island.open_panel)
        if ctx.updater.state == "available" and ctx.updater.info:
            menu.addAction(t("upd.tray", v=ctx.updater.info["version"]), ctx.updater.install)
            menu.addSeparator()
        menu.addAction(t("tab.capture"), ctx.capture.area)
        ga = menu.addAction(t("game.title") + (f"  ({ctx.game_hotkey})" if ctx.game_hotkey else ""))
        ga.setCheckable(True)
        ga.setChecked(ctx.game.manual)
        ga.toggled.connect(ctx.game.set_manual)
        menu.addAction(t("tab.settings"), lambda: island.open_panel("settings"))
        menu.addSeparator()
        menu.addAction(t("tray.quit"), app.quit)
    build_menu()
    ctx.on_language.append(build_menu)
    ctx.game.changed.connect(lambda *_: QTimer.singleShot(0, build_menu))

    # ---- otomatik guncelleme
    from mercan.updater import installed_mode

    def on_update(code, data):
        if code == "available":
            QTimer.singleShot(0, build_menu)
            if ctx.updater._silent:
                ctx.notes_center.notify(t("upd.notify_title"), t("upd.notify_body", v=data["version"]))
                if SETTINGS.data.get("auto_install", True) and installed_mode() and data.get("url"):
                    try_auto_install()

    def try_auto_install():
        # panel acikken ya da oyun modundayken kullaniciyi bolme; 10 dk sonra tekrar dene
        if island.expanded or ctx.game.active:
            QTimer.singleShot(10 * 60 * 1000, try_auto_install)
            return
        ctx.updater.install()
    ctx.updater.status.connect(on_update)
    tray.setContextMenu(menu)
    tray.activated.connect(lambda r: island.open_panel()
                           if r == QSystemTrayIcon.ActivationReason.Trigger else None)
    tray.show()

    if IS_WIN:
        import winsound
        def beep(*_):
            if not (ctx.game.active and SETTINGS.data.get("game_quiet", True)):
                winsound.MessageBeep(winsound.MB_ICONASTERISK)
        ctx.notes_center.notified.connect(beep)
    if SETTINGS.data.get("autostart"):
        set_autostart(True)  # yol degistiyse guncelle

    app.aboutToQuit.connect(ctx.notes.flush)
    app.aboutToQuit.connect(ctx.clipboard.store.save)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
