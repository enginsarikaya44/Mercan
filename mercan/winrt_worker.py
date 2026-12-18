"""WinRT islerini (medya oturumu, Wi-Fi/Bluetooth radyolari) ayri bir
asyncio dongusunde calistirir ve sonuclari Qt sinyalleriyle gonderir."""
import asyncio
import datetime as dt
import threading

from PyQt6.QtCore import QObject, pyqtSignal

from . import system
from .config import IS_WIN

PLAYING = 4  # GlobalSystemMediaTransportControlsSessionPlaybackStatus.PLAYING


def _secs(v):
    if v is None:
        return 0.0
    if isinstance(v, dt.timedelta):
        return v.total_seconds()
    try:
        return float(v) / 10_000_000  # 100 ns tick
    except Exception:
        return 0.0


class WinRTWorker(QObject):
    media_changed = pyqtSignal(dict)
    cover_changed = pyqtSignal(bytes)
    radios_changed = pyqtSignal(dict)  # {"wifi": True/False/None, "bluetooth": ...}

    def __init__(self):
        super().__init__()
        self.available = False
        self.last = None
        self.loop = None
        self._manager = None
        self._last_key = None
        self._radios = {}
        if IS_WIN:
            threading.Thread(target=self._run, daemon=True, name="winrt").start()

    # ------------------------------------------------------------ dongu
    def _run(self):
        try:
            try:
                from winrt import _winrt
                _winrt.init_apartment(_winrt.MTA)
            except Exception:
                pass
            from winrt.windows.media.control import (  # noqa: F401
                GlobalSystemMediaTransportControlsSessionManager)
            self.available = True
        except Exception:
            self.available = False
            return
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        self.loop.create_task(self._poll_media())
        self.loop.run_forever()

    def _submit(self, coro_fn, *args):
        if self.loop is None:
            return False
        asyncio.run_coroutine_threadsafe(coro_fn(*args), self.loop)
        return True

    # ------------------------------------------------------------ medya
    async def _session(self):
        from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as M
        if self._manager is None:
            self._manager = await M.request_async()
        return self._manager.get_current_session()

    async def _poll_media(self):
        while True:
            try:
                await self._read_media()
            except Exception:
                self._manager = None
            await asyncio.sleep(1.0)

    async def _read_media(self):
        s = await self._session()
        if s is None:
            if self._last_key is not None:
                self._last_key = None
                self.last = {"active": False}
                self.media_changed.emit(self.last)
            return
        props = await s.try_get_media_properties_async()
        info = s.get_playback_info()
        status = int(info.playback_status) if info else 0
        playing = status == PLAYING
        tl = s.get_timeline_properties()
        pos = _secs(tl.position) if tl else 0.0
        end = _secs(tl.end_time) if tl else 0.0
        if tl and playing:
            try:
                lu = tl.last_updated_time
                if isinstance(lu, dt.datetime):
                    now = dt.datetime.now(lu.tzinfo or dt.timezone.utc)
                    pos += max(0.0, (now - lu).total_seconds())
            except Exception:
                pass
        if end > 0:
            pos = min(pos, end)
        title = props.title or ""
        artist = props.artist or props.album_artist or ""
        app = (s.source_app_user_model_id or "").split("!")[-1].replace(".exe", "")
        self.last = {
            "active": True, "title": title, "artist": artist, "app": app,
            "aumid": s.source_app_user_model_id or "",
            "album": getattr(props, "album_title", "") or "",
            "playing": playing, "position": pos, "duration": end,
        }
        self.media_changed.emit(self.last)
        key = (title, artist)
        if key != self._last_key:
            self._last_key = key
            data = await self._thumbnail(props)
            self.cover_changed.emit(data or b"")

    async def _thumbnail(self, props):
        try:
            ref = props.thumbnail
            if ref is None:
                return None
            from winrt.windows.storage.streams import Buffer, DataReader, InputStreamOptions
            stream = await ref.open_read_async()
            size = int(stream.size)
            if size <= 0 or size > 20_000_000:
                return None
            buf = Buffer(size)
            await stream.read_async(buf, size, InputStreamOptions.READ_AHEAD)
            try:
                return bytes(memoryview(buf))[: buf.length]
            except Exception:
                reader = DataReader.from_buffer(buf)
                out = bytearray(buf.length)
                reader.read_bytes(out)
                return bytes(out)
        except Exception:
            return None

    async def _cmd(self, name, arg=None):
        try:
            s = await self._session()
            if s is None:
                raise RuntimeError
            if name == "toggle":
                await s.try_toggle_play_pause_async()
            elif name == "next":
                await s.try_skip_next_async()
            elif name == "prev":
                await s.try_skip_previous_async()
            elif name == "seek":
                await s.try_change_playback_position_async(int(arg * 10_000_000))
            await asyncio.sleep(0.15)
            await self._read_media()
        except Exception:
            vk = {"toggle": system.VK_MEDIA_PLAY_PAUSE, "next": system.VK_MEDIA_NEXT,
                  "prev": system.VK_MEDIA_PREV}.get(name)
            if vk:
                system.press_key(vk)

    def media(self, name, arg=None):
        if not self._submit(self._cmd, name, arg):
            vk = {"toggle": system.VK_MEDIA_PLAY_PAUSE, "next": system.VK_MEDIA_NEXT,
                  "prev": system.VK_MEDIA_PREV}.get(name)
            if vk:
                system.press_key(vk)

    # ------------------------------------------------------------ radyolar
    async def _load_radios(self):
        from winrt.windows.devices.radios import Radio
        try:
            await Radio.request_access_async()
        except Exception:
            pass
        radios = await Radio.get_radios_async()
        found = {}
        for i in range(radios.size):
            r = radios.get_at(i)
            kind = int(r.kind)  # 1 = WiFi, 2 = Bluetooth
            if kind == 1:
                found.setdefault("wifi", r)
            elif kind == 2:
                found.setdefault("bluetooth", r)
        self._radios = found

    def _radio_state(self):
        return {k: int(r.state) == 1 for k, r in self._radios.items()}  # 1 = On

    async def _refresh_radios(self):
        try:
            await self._load_radios()
            self.radios_changed.emit(self._radio_state())
        except Exception:
            self.radios_changed.emit({})

    async def _set_radio(self, kind, on):
        try:
            if kind not in self._radios:
                await self._load_radios()
            r = self._radios.get(kind)
            if r is None:
                raise RuntimeError
            from winrt.windows.devices.radios import RadioState
            await r.set_state_async(RadioState.ON if on else RadioState.OFF)
            await asyncio.sleep(0.3)
            self.radios_changed.emit(self._radio_state())
        except Exception:
            system.open_target("ms-settings:network-wifi" if kind == "wifi" else "ms-settings:bluetooth")
            self.radios_changed.emit(self._radio_state() if self._radios else {})

    def refresh_radios(self):
        if not self._submit(self._refresh_radios):
            self.radios_changed.emit({})

    def set_radio(self, kind, on):
        if not self._submit(self._set_radio, kind, on):
            system.open_target("ms-settings:network-wifi" if kind == "wifi" else "ms-settings:bluetooth")
