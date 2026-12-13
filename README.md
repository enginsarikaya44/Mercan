# Mercan

Windows 11 için Dinamik Ada. Ekranın üst ortasında küçük bir hap durur: saat (AM/PM), gün ve tarih, hava durumu. Üzerine gelince panele dönüşür. Türkçe ve İngilizce.

## Kurulum dosyası (installer)

**`installer_yap.bat`** çalıştır. Sırasıyla: Python paketlerini kurar → `Mercan.exe`'yi üretir → Inno Setup yoksa winget ile kurar → **`dist\Mercan-Setup-0.3.0.exe`** oluşturur.

Kurulum dosyası:
- Yönetici izni istemez (`%LOCALAPPDATA%\Programs\Mercan` içine kurar)
- Başlat menüsü kısayolu, isteğe bağlı masaüstü kısayolu ve "Windows açılınca başlat" seçeneği sunar
- Türkçe/İngilizce kurulum ekranı, eski sürüm açıksa kapatıp üzerine kurar
- Ayarlar > Uygulamalar'dan normal şekilde kaldırılır

GitHub kullanıyorsan `.github/workflows/build.yml` hazır: depoya yükleyince Actions sekmesinde Setup.exe kendiliğinden oluşur.

## Python ile çalıştırma

1. Python 3.10+ kurulu olsun (python.org, kurarken "Add to PATH" işaretli).
2. Klasördeki **`kur_ve_calistir.bat`** dosyasına çift tıkla. İlk seferde paketleri kurar ve uygulamayı başlatır.
3. Sonraki açılışlar için aynı dosyayı kullan ya da Ayarlar sekmesinden "Windows açılınca başlat"ı aç.

Tek dosyalık program istersen `exe_yap.bat` çalıştır → `dist\Mercan\Mercan.exe` (Mercan logosuyla).

## Kullanım

| | |
|---|---|
| Hapın üzerine gel | Panel açılır, fare çıkınca kapanır |
| **Alt+Space** | Aramayı açar/kapatır (alınmışsa Ctrl+Alt+Space) |
| **Ctrl+Alt+S** | Alan seçerek ekran görüntüsü (alınmışsa Alt+Shift+S) |
| EN / TR düğmesi | Dili anında değiştirir |
| Hapa dosya sürükle | Otomatik olarak Dosya rafına düşer |
| 📌 düğmesi | Paneli açık tutar |
| Esc | Paneli kapatır |
| Tepsi simgesi | Aç / Ayarlar / Çık |

## Sekmeler

- **Müzik** – Spotify, YouTube, tarayıcı vb. ne çalıyorsa: kapak, başlık, oynat/duraklat, ileri/geri, ilerleme çubuğu (sürükleyip sarabilirsin), ses ve sessiz.
- **Ara** – Başlat menüsündeki uygulamalar, Windows ayar sayfaları, Masaüstü/Belgeler/İndirilenler/Resimler/Müzik/Videolar içindeki dosyalar. `12*(3+4)` gibi hesap da yapar, Enter sonucu kopyalar.
- **Yapay zekâ** – Sitelerin kendi logolarıyla (ilk açılışta indirilir): ChatGPT, Claude, Gemini, Perplexity, Copilot, Grok, DeepSeek, Meta AI, Mistral, Qwen, Kimi, NotebookLM, Poe, HuggingChat. Üstteki kutuya soru yazarsan destekleyen sitelerde soru doğrudan açılır, diğerlerinde panoya kopyalanır.
- **Hava durumu** – Konumuna göre (IP'den) ya da aradığın şehir için anlık durum, 8 saatlik ve 7 günlük tahmin. °C/°F. Hapta da sıcaklık görünür. Veri: Open-Meteo (ücretsiz, anahtar gerekmez).
- **Sistem** – İşlemci, ekran kartı (GPU), bellek kullanımı canlı grafiklerle; disk, ağ hızı, açık kalma süresi. NVIDIA kartlarda GPU sıcaklığı ve VRAM da görünür.
- **Ekran görüntüsü** – Alan seç, tam ekran, etkin pencere, 3 sn gecikmeli. `Resimler\Screenshots\Mercan` klasörüne PNG kaydeder ve panoya kopyalar. Son görüntüler sekmede listelenir.
- **Pano geçmişi** – Kopyaladığın son 200 metin, bağlantı, görsel ve dosya. Tıkla = tekrar kopyala, sağ tık = sabitle/sil. Şifre yöneticilerinin "geçmişe ekleme" işaretli kopyaları kaydedilmez.
- **Dosya rafı** – Dosyaları bırak, sonra istediğin klasöre/uygulamaya sürükle. Dosyaların kopyası alınmaz, sadece yolları tutulur.
- **Hızlı ayarlar** – Ses, parlaklık, pil, Wi-Fi ve Bluetooth aç/kapa, uçak modu, ekran görüntüsü, kilitle, Görev Yöneticisi, gece ışığı, enerji tasarrufu.
- **Notlar** – Otomatik kaydedilen notlar.
- **Bildirimler** – Hatırlatıcı ve zamanlayıcılar: `10dk çay`, `18:30 toplantı`, `1 saat 30 dk mola`, `yarın 09:00 dişçi`. Süre dolunca ada kısa bir mesajla uzar ve ses çıkarır. Pil %20'nin altına inince de uyarır.
- **Ayarlar** – Türkçe/English, °C/°F, Windows ile başlat, açılma gecikmesi.
  **Görünüm:** 6 tema (Mercan, Okyanus, Orman, Gün batımı, Gece, Açık), hazır vurgu renkleri ya da istediğin rengi seçme, opaklık.

Panel her sekmede içeriği kadar yer kaplar; boş alan bırakmaz.

## Bilinen sınırlar

- **Diğer uygulamaların Windows bildirimleri okunamıyor.** Windows buna yalnızca Store paketli uygulamalarda izin veriyor. Bildirimler sekmesi Mercan'ın kendi hatırlatıcı/zamanlayıcı/pil bildirimlerini gösterir.
- **Parlaklık** dizüstü ekranlarda çalışır. Masaüstü monitörde ancak monitör DDC/CI destekliyorsa çalışır.
- **Uçak modu, gece ışığı, enerji tasarrufu** doğrudan değiştirilemiyor, ilgili Windows ayar sayfasını açar.
- Görev çubuğunun yerine geçen dock bu sürümde yok (PixaDock zaten bu işi yapıyor).
- GPU kullanımı Windows'un "GPU Engine" performans sayaçlarından okunur (Görev Yöneticisi'yle aynı kaynak). Sıcaklık yalnızca NVIDIA'da (nvidia-smi ile).

Veriler: `%APPDATA%\Mercan` (ayarlar, pano, notlar, hatırlatıcılar, `error.log`).

## Dosya yapısı

```
main.py                  giriş noktası, tepsi, kısayol, tek kopya kontrolü
mercan/island.py        hap ↔ panel penceresi ve animasyon
mercan/winrt_worker.py  medya oturumu + Wi-Fi/Bluetooth (WinRT)
mercan/system.py        ses, parlaklık, pil, medya tuşları, Alt+Space
mercan/stores.py        pano, raf, notlar, bildirim/hatırlatıcı
mercan/search_index.py  uygulama/ayar/dosya dizini + hesap makinesi
mercan/weather.py        hava durumu servisi + hava ikonları
mercan/sysmon.py         CPU / GPU / RAM / disk / ağ
mercan/capture.py        ekran görüntüsü ve alan seçici
mercan/favicons.py       yapay zekâ sitelerinin logoları
mercan/logo.py           Mercan logosu
mercan/pages/*.py        her sekme ayrı dosya
mercan/i18n.py          TR/EN metinler
mercan/theme.py         renkler, ikonlar, stil
```
