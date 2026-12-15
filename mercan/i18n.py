"""Turkce / Ingilizce metinler."""
from .config import SETTINGS

STRINGS = {
    # sekmeler
    "tab.music": ("Müzik", "Music"),
    "tab.search": ("Ara", "Search"),
    "tab.ai": ("Yapay zekâ", "AI"),
    "tab.clipboard": ("Pano geçmişi", "Clipboard"),
    "tab.shelf": ("Dosya rafı", "File shelf"),
    "tab.quick": ("Hızlı ayarlar", "Quick settings"),
    "tab.notes": ("Notlar", "Notes"),
    "tab.notifications": ("Bildirimler", "Notifications"),
    "tab.settings": ("Ayarlar", "Settings"),
    "pin": ("Açık tut", "Keep open"),
    # muzik
    "music.nothing": ("Şu an bir şey çalmıyor", "Nothing is playing"),
    "music.hint": ("Spotify, YouTube ya da herhangi bir oynatıcıda müzik başlat.",
                   "Start music in Spotify, YouTube or any player."),
    "music.instrumental": ("Enstrümantal", "Instrumental"),
    "music.not_synced": ("Sözler bulundu ama senkronlu değil", "Lyrics found but not synced"),
    "music.no_lyrics": ("Bu şarkı için söz bulunamadı", "No lyrics found for this song"),
    "settings.pill_lyrics": ("Hapta şarkı sözünü göster", "Show lyrics in the pill"),
    "music.unknown_artist": ("Bilinmeyen sanatçı", "Unknown artist"),
    "volume": ("Ses", "Volume"),
    "brightness": ("Parlaklık", "Brightness"),
    # arama
    "search.placeholder": ("Uygulama, ayar ya da dosya ara…  (Alt+Space)",
                           "Search apps, settings or files…  (Alt+Space)"),
    "search.app": ("Uygulama", "App"),
    "search.setting": ("Ayar", "Setting"),
    "search.file": ("Dosya", "File"),
    "search.folder": ("Klasör", "Folder"),
    "search.web": ("Web'de ara: {q}", "Search the web: {q}"),
    "search.calc": ("Sonuç — kopyalamak için Enter", "Result — press Enter to copy"),
    "search.indexing": ("Dizin hazırlanıyor…", "Building index…"),
    # ai
    "ai.placeholder": ("Bir şey sor (isteğe bağlı), sonra bir asistan seç",
                       "Ask something (optional), then pick an assistant"),
    "ai.copied": ("Soru panoya kopyalandı, yapıştırman yeterli", "Question copied, just paste it"),
    # pano
    "clip.all": ("Tümü", "All"),
    "clip.text": ("Metin", "Text"),
    "clip.links": ("Bağlantılar", "Links"),
    "clip.images": ("Görseller", "Images"),
    "clip.files": ("Dosyalar", "Files"),
    "clip.search": ("Ara", "Search"),
    "clip.clear": ("Temizle", "Clear"),
    "clip.copied": ("Panoya kopyalandı", "Copied to clipboard"),
    "clip.pin": ("Sabitle", "Pin"),
    "clip.unpin": ("Sabitlemeyi kaldır", "Unpin"),
    "clip.delete": ("Sil", "Delete"),
    "clip.empty": ("Kopyaladığın şeyler burada görünecek (son 200 öğe).",
                   "Things you copy will show up here (last 200 items)."),
    "clip.image": ("Görsel", "Image"),
    "clip.nfiles": ("{n} dosya", "{n} files"),
    # raf
    "shelf.count": ("Rafta {n} öğe", "{n} on the shelf"),
    "shelf.copy": ("Kopyala", "Copy"),
    "shelf.drag": ("Hepsini sürükle", "Drag all"),
    "shelf.clear": ("Temizle", "Clear"),
    "shelf.empty": ("Dosyaları buraya bırak, sonra istediğin yere sürükleyip çıkar.",
                    "Drop files here, then drag them out wherever you need."),
    "shelf.remove": ("Raftan kaldır", "Remove from shelf"),
    "shelf.open": ("Aç", "Open"),
    "shelf.reveal": ("Klasörde göster", "Show in folder"),
    # hizli ayarlar
    "quick.wifi": ("Wi-Fi", "Wi-Fi"),
    "quick.bluetooth": ("Bluetooth", "Bluetooth"),
    "quick.airplane": ("Uçak modu", "Airplane mode"),
    "quick.screenshot": ("Ekran görüntüsü", "Screenshot"),
    "quick.lock": ("Kilitle", "Lock"),
    "quick.taskmgr": ("Görev Yöneticisi", "Task Manager"),
    "quick.nightlight": ("Gece ışığı", "Night light"),
    "quick.energy": ("Enerji tasarrufu", "Energy saver"),
    "quick.battery": ("Pil %{p}", "Battery {p}%"),
    "quick.charging": ("şarj oluyor", "charging"),
    "quick.no_brightness": ("Bu ekranda parlaklık ayarlanamıyor", "Brightness not supported on this display"),
    "quick.mute": ("Sessiz", "Mute"),
    # notlar
    "notes.new": ("Yeni not", "New note"),
    "notes.delete": ("Sil", "Delete"),
    "notes.placeholder": ("Yazmaya başla… (otomatik kaydedilir)", "Start typing… (saved automatically)"),
    "notes.untitled": ("Başlıksız not", "Untitled note"),
    # bildirimler
    "notif.placeholder": ("Hatırlatıcı: \"10dk çay\", \"18:30 toplantı\", \"1 saat mola\"",
                          "Reminder: \"10m tea\", \"18:30 meeting\", \"1h break\""),
    "notif.add": ("Ekle", "Add"),
    "notif.upcoming": ("Yaklaşan", "Upcoming"),
    "notif.history": ("Bildirimler", "Notifications"),
    "notif.clear": ("Temizle", "Clear"),
    "notif.timer": ("Zamanlayıcı", "Timer"),
    "notif.timer_done": ("{m} dakikalık zamanlayıcı bitti", "{m}-minute timer finished"),
    "notif.reminder": ("Hatırlatıcı", "Reminder"),
    "notif.bad": ("Zamanı anlayamadım. Örnek: 10dk çay ya da 18:30 toplantı",
                  "Couldn't read the time. Example: 10m tea or 18:30 meeting"),
    "notif.added": ("Hatırlatıcı kuruldu: {when}", "Reminder set: {when}"),
    "notif.battery_low": ("Pil azaldı: %{p}", "Battery low: {p}%"),
    "notif.empty": ("Henüz bildirim yok.", "No notifications yet."),
    "notif.cancel": ("İptal et", "Cancel"),
    # ayarlar
    "settings.lang": ("Dil", "Language"),
    "settings.autostart": ("Windows açılınca başlat", "Start with Windows"),
    "settings.hover": ("Açılma gecikmesi", "Open delay"),
    "settings.hotkey": ("Kısayol: {k}  — aramayı açar/kapatır", "Shortcut: {k}  — toggles search"),
    "settings.quit": ("Mercan'dan çık", "Quit Mercan"),
    "settings.data": ("Veri klasörü", "Data folder"),
    "tab.weather": ("Hava durumu", "Weather"),
    "tab.system": ("Sistem", "System"),
    "tab.capture": ("Ekran görüntüsü", "Screenshot"),
    "lang.toggle": ("Dili değiştir (TR/EN)", "Switch language (TR/EN)"),
    # hava
    "weather.search": ("Şehir ara… (boş bırak = konumum)", "Search city… (empty = my location)"),
    "weather.loading": ("Hava durumu alınıyor…", "Loading weather…"),
    "weather.error": ("Hava durumu alınamadı. İnternet bağlantını kontrol et.", "Couldn't load weather. Check your connection."),
    "weather.feels": ("Hissedilen {v}", "Feels like {v}"),
    "weather.humidity": ("Nem %{v}", "Humidity {v}%"),
    "weather.wind": ("Rüzgâr {v} km/s", "Wind {v} km/h"),
    "weather.rain": ("Yağış %{v}", "Rain {v}%"),
    "weather.today": ("Bugün", "Today"),
    "weather.now": ("Şimdi", "Now"),
    "weather.unit": ("Sıcaklık birimi", "Temperature unit"),
    "weather.auto": ("Konumum", "My location"),
    "weather.source": ("Veri: Open-Meteo", "Data: Open-Meteo"),
    # sistem
    "sys.cpu": ("İşlemci", "CPU"),
    "sys.gpu": ("Ekran kartı", "GPU"),
    "sys.ram": ("Bellek", "Memory"),
    "sys.disk": ("Disk C:", "Disk C:"),
    "sys.net": ("Ağ", "Network"),
    "sys.gpu_na": ("GPU verisi okunamadı", "GPU data unavailable"),
    "sys.taskmgr": ("Görev Yöneticisi", "Task Manager"),
    "sys.uptime": ("Açık kalma süresi {v}", "Uptime {v}"),
    # ekran goruntusu
    "cap.area": ("Alan seç", "Select area"),
    "cap.full": ("Tam ekran", "Full screen"),
    "cap.window": ("Etkin pencere", "Active window"),
    "cap.delay": ("3 sn gecikmeli", "3 s delay"),
    "cap.saved": ("Ekran görüntüsü kaydedildi ve kopyalandı", "Screenshot saved and copied"),
    "cap.folder": ("Klasörü aç", "Open folder"),
    "cap.hint": ("Kısayol: {k}. Sürükleyerek alan seç, Esc ile vazgeç. Görüntü panoya da kopyalanır.",
                 "Shortcut: {k}. Drag to select an area, Esc to cancel. The image is also copied."),
    "cap.overlay": ("Sürükleyerek alan seç  ·  Esc ile vazgeç", "Drag to select an area  ·  Esc to cancel"),
    "cap.recent": ("Son görüntüler", "Recent"),
    "cap.empty": ("Henüz ekran görüntüsü yok.", "No screenshots yet."),
    "cap.copy": ("Kopyala", "Copy"),
    "cap.open": ("Aç", "Open"),
    "cap.delete": ("Sil", "Delete"),
    "settings.general": ("Genel", "General"),
    "settings.look": ("Görünüm", "Appearance"),
    "settings.theme": ("Tema", "Theme"),
    "settings.accent": ("Vurgu rengi", "Accent color"),
    "settings.accent_pick": ("Renk seç…", "Pick color…"),
    "settings.accent_reset": ("Temanınki", "Theme default"),
    "settings.opacity": ("Opaklık", "Opacity"),
    "tab.timer": ("Zamanlayıcı", "Timer"),
    "timer.countdown": ("Geri sayım", "Countdown"),
    "timer.stopwatch": ("Kronometre", "Stopwatch"),
    "timer.m": ("{n} dk", "{n} min"),
    "timer.h": ("{n} saat", "{n} h"),
    "timer.min_short": ("dk", "min"),
    "timer.custom": ("Özel süre: 7:30, 12, 90sn, 1sa", "Custom: 7:30, 12, 90s, 1h"),
    "timer.set": ("Başlat", "Start"),
    "timer.bad": ("Süreyi anlayamadım. Örnek: 7:30 ya da 12", "Couldn't read that. Example: 7:30 or 12"),
    "timer.start": ("Başlat", "Start"),
    "timer.pause": ("Duraklat", "Pause"),
    "timer.resume": ("Devam", "Resume"),
    "timer.stop": ("Durdur", "Stop"),
    "timer.reset": ("Sıfırla", "Reset"),
    "timer.lap": ("Tur", "Lap"),
    "timer.laps": ("{n} tur", "{n} laps"),
    "timer.of": ("toplam {v}", "of {v}"),
    "timer.paused": ("duraklatıldı", "paused"),
    "timer.done": ("süre doldu!", "time's up!"),
    "timer.ready": ("hazır", "ready"),
    "timer.finished": ("{v} süre doldu", "{v} timer finished"),
    "game.title": ("Oyun modu", "Game mode"),
    "game.on": ("Oyun modu açık · Ctrl+Alt+G ile kapat", "Game mode on · Ctrl+Alt+G to turn off"),
    "game.off": ("Oyun modu kapandı", "Game mode off"),
    "game.missed": ("Oyun modundayken {n} bildirim geldi", "{n} notifications while in game mode"),
    "settings.auto_fs": ("Tam ekran uygulamada (oyun, video) adayı gizle", "Hide the island in full-screen apps (games, video)"),
    "settings.game_quiet": ("Oyun modunda bildirim sesini ve mesajlarını ertele", "Hold notification sounds and pop-ups in game mode"),
    "quick.game": ("Oyun modu", "Game mode"),
    "settings.pill_size": ("Hap boyutu", "Pill size"),
    "settings.pill_width": ("Hap genişliği", "Pill width"),
    "settings.notch_size": ("Çentik boyutu", "Notch size"),
    "settings.panel_size": ("Panel boyutu", "Panel size"),
    "settings.sizes": ("Boyutlar", "Sizes"),
    "settings.restart_apply": ("Yeniden başlat ve uygula", "Restart to apply"),
    "settings.panel_hint": ("Panel boyutu yeniden başlatınca uygulanır", "Panel size applies after a restart"),
    "settings.clock_size": ("Saat boyutu", "Clock size"),
    "settings.auto_hide": ("Otomatik gizle (fare üst kenara gelince açılır)", "Auto-hide (shows when the mouse reaches the top edge)"),
    "settings.hide_style": ("Gizlenme stili", "Hide style"),
    "settings.hide_notch": ("Çentik", "Notch"),
    "settings.hide_line": ("İnce çizgi", "Thin line"),
    "settings.auto_hide_delay": ("Gizlenme gecikmesi", "Hide delay"),
    "upd.title": ("Güncellemeler", "Updates"),
    "upd.check": ("Denetle", "Check now"),
    "upd.install": ("Şimdi güncelle", "Update now"),
    "upd.auto_check": ("Güncellemeleri otomatik denetle", "Check for updates automatically"),
    "upd.auto_install": ("Bulununca otomatik indir ve kur", "Download and install automatically"),
    "upd.checking": ("Denetleniyor…", "Checking…"),
    "upd.none": ("Mercan güncel ({v})", "Mercan is up to date ({v})"),
    "upd.available": ("Yeni sürüm var: {v}", "New version available: {v}"),
    "upd.downloading": ("İndiriliyor… %{p}", "Downloading… {p}%"),
    "upd.installing": ("Kuruluyor, Mercan birazdan yeniden açılacak…", "Installing, Mercan will reopen shortly…"),
    "upd.error": ("Denetlenemedi: {e}", "Couldn't check: {e}"),
    "upd.no_release": ("GitHub'da henüz yayınlanmış sürüm yok", "No published release on GitHub yet"),
    "upd.notify_title": ("Güncelleme var", "Update available"),
    "upd.notify_body": ("Mercan {v} hazır", "Mercan {v} is ready"),
    "upd.source_mode": ("Python'dan çalışıyor: sürüm sayfası açılır", "Running from source: opens the release page"),
    "upd.tray": ("Güncelle: {v}", "Update to {v}"),
    "tray.open": ("Adayı aç", "Open island"),
    "tray.quit": ("Çık", "Quit"),
}

DAYS = (("Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"),
        ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"))
DAYS_LONG = (("Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"),
             ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"))
MONTHS = (("Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"),
          ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"))

_LANG = 0 if SETTINGS.data.get("lang", "tr") == "tr" else 1


def t(key, **kw):
    pair = STRINGS.get(key)
    s = pair[_LANG] if pair else key
    return s.format(**kw) if kw else s


def lang():
    return "tr" if _LANG == 0 else "en"


def set_lang(code):
    global _LANG
    _LANG = 0 if code == "tr" else 1
    SETTINGS.data["lang"] = lang()
    SETTINGS.save()


def clock(d):
    """12 saatlik AM/PM: 9:04 PM"""
    h = d.hour % 12 or 12
    return f"{h}:{d.minute:02d} {'AM' if d.hour < 12 else 'PM'}"


def short_date(d):
    """Paz, 13 Ara  /  Sun, Dec 13"""
    if _LANG == 0:
        return f"{DAYS[0][d.weekday()]}, {d.day} {MONTHS[0][d.month - 1]}"
    return f"{DAYS[1][d.weekday()]}, {MONTHS[1][d.month - 1]} {d.day}"


def long_date(d):
    if _LANG == 0:
        return f"{d.day} {MONTHS[0][d.month - 1]} {d.year}, {DAYS_LONG[0][d.weekday()]}"
    return f"{DAYS_LONG[1][d.weekday()]}, {MONTHS[1][d.month - 1]} {d.day}, {d.year}"


def day_name(d):
    return DAYS[_LANG][d.weekday()]
