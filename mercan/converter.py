"""Kur ve birim cevirici. Arama kutusunda calisir:
'100 usd', '100 dolar kac tl', '250 eur to usd', '5 km mil', '30 c f', '2 gb mb', '60 mph kmh'.

Kurlar: open.er-api.com (anahtarsiz, gunluk), yedek: Frankfurter (ECB). 6 saat onbellek.
"""
import json
import re
import threading
import time
import urllib.request

from PyQt6.QtCore import QObject, pyqtSignal

from .config import JsonStore

# ------------------------------------------------------------------ birimler
# (kategori, carpan -> taban birime). Sicaklik ayri ele alinir.
UNITS = {
    # uzunluk (metre)
    "mm": ("len", 0.001), "milimetre": ("len", 0.001), "millimeter": ("len", 0.001),
    "cm": ("len", 0.01), "santimetre": ("len", 0.01), "santim": ("len", 0.01), "centimeter": ("len", 0.01),
    "m": ("len", 1.0), "metre": ("len", 1.0), "meter": ("len", 1.0),
    "km": ("len", 1000.0), "kilometre": ("len", 1000.0), "kilometer": ("len", 1000.0),
    "in": ("len", 0.0254), "inç": ("len", 0.0254), "inc": ("len", 0.0254), "inch": ("len", 0.0254), '"': ("len", 0.0254),
    "ft": ("len", 0.3048), "feet": ("len", 0.3048), "foot": ("len", 0.3048), "fit": ("len", 0.3048),
    "yd": ("len", 0.9144), "yard": ("len", 0.9144), "yarda": ("len", 0.9144),
    "mi": ("len", 1609.344), "mil": ("len", 1609.344), "mile": ("len", 1609.344), "miles": ("len", 1609.344),
    "nmi": ("len", 1852.0), "denizmili": ("len", 1852.0),
    # agirlik (kilogram)
    "mg": ("mass", 1e-6), "g": ("mass", 0.001), "gr": ("mass", 0.001), "gram": ("mass", 0.001),
    "kg": ("mass", 1.0), "kilo": ("mass", 1.0), "kilogram": ("mass", 1.0),
    "t": ("mass", 1000.0), "ton": ("mass", 1000.0),
    "lb": ("mass", 0.45359237), "lbs": ("mass", 0.45359237), "pound": ("mass", 0.45359237), "libre": ("mass", 0.45359237),
    "oz": ("mass", 0.028349523125), "ons": ("mass", 0.028349523125), "ounce": ("mass", 0.028349523125),
    "st": ("mass", 6.35029318), "stone": ("mass", 6.35029318),
    # hacim (litre)
    "ml": ("vol", 0.001), "cl": ("vol", 0.01), "dl": ("vol", 0.1),
    "l": ("vol", 1.0), "lt": ("vol", 1.0), "litre": ("vol", 1.0), "liter": ("vol", 1.0),
    "m3": ("vol", 1000.0), "galon": ("vol", 3.785411784), "gal": ("vol", 3.785411784), "gallon": ("vol", 3.785411784),
    "floz": ("vol", 0.0295735295625), "cup": ("vol", 0.2365882365), "bardak": ("vol", 0.2),
    "pint": ("vol", 0.473176473), "quart": ("vol", 0.946352946),
    # hiz (m/s)
    "m/s": ("speed", 1.0), "ms": ("speed", 1.0),
    "km/h": ("speed", 1 / 3.6), "kmh": ("speed", 1 / 3.6), "km/s": ("speed", 1 / 3.6), "kmsa": ("speed", 1 / 3.6),
    "mph": ("speed", 0.44704), "knot": ("speed", 0.514444), "kn": ("speed", 0.514444), "knot(s)": ("speed", 0.514444),
    # veri (bayt)
    "b": ("data", 1.0), "byte": ("data", 1.0), "bayt": ("data", 1.0),
    "kb": ("data", 1024.0), "mb": ("data", 1024.0 ** 2), "gb": ("data", 1024.0 ** 3), "tb": ("data", 1024.0 ** 4),
    "bit": ("data", 1 / 8), "mbit": ("data", 1e6 / 8), "gbit": ("data", 1e9 / 8),
    # alan (m2)
    "m2": ("area", 1.0), "km2": ("area", 1e6), "cm2": ("area", 1e-4), "dönüm": ("area", 1000.0),
    "donum": ("area", 1000.0), "hektar": ("area", 10000.0), "ha": ("area", 10000.0), "acre": ("area", 4046.8564224),
    "ft2": ("area", 0.09290304),
    # zaman (saniye)
    "sn": ("time", 1.0), "saniye": ("time", 1.0), "sec": ("time", 1.0), "s": ("time", 1.0),
    "dk": ("time", 60.0), "dakika": ("time", 60.0), "min": ("time", 60.0),
    "sa": ("time", 3600.0), "saat": ("time", 3600.0), "h": ("time", 3600.0), "hour": ("time", 3600.0),
    "gün": ("time", 86400.0), "gun": ("time", 86400.0), "day": ("time", 86400.0), "days": ("time", 86400.0),
    "hafta": ("time", 604800.0), "week": ("time", 604800.0), "yıl": ("time", 31557600.0), "year": ("time", 31557600.0),
}
TEMPS = {"c": "C", "°c": "C", "celsius": "C", "santigrat": "C", "derece": "C",
         "f": "F", "°f": "F", "fahrenheit": "F", "k": "K", "kelvin": "K"}
DEFAULT_TARGET = {"km": "mi", "mi": "km", "mil": "km", "m": "ft", "ft": "m", "cm": "in", "in": "cm", "inç": "cm",
                  "kg": "lb", "lb": "kg", "lbs": "kg", "g": "oz", "oz": "g", "l": "gal", "gal": "l", "galon": "l",
                  "mph": "km/h", "km/h": "mph", "kmh": "mph", "gb": "mb", "mb": "gb", "tb": "gb",
                  "m2": "ft2", "ft2": "m2", "acre": "dönüm", "dönüm": "m2", "ml": "floz", "floz": "ml"}
PRETTY = {"mi": "mil", "in": "inç", "ft": "ft", "km/h": "km/s", "kmh": "km/s", "l": "L", "lb": "lb",
          "m2": "m²", "km2": "km²", "cm2": "cm²", "ft2": "ft²", "m3": "m³"}

# ------------------------------------------------------------------ para birimleri
CUR_ALIASES = {
    "tl": "TRY", "try": "TRY", "₺": "TRY", "lira": "TRY", "türklirası": "TRY",
    "$": "USD", "usd": "USD", "dolar": "USD", "dollar": "USD", "dolları": "USD",
    "€": "EUR", "eur": "EUR", "euro": "EUR", "avro": "EUR",
    "£": "GBP", "gbp": "GBP", "sterlin": "GBP", "pound sterling": "GBP",
    "¥": "JPY", "jpy": "JPY", "yen": "JPY", "chf": "CHF", "frank": "CHF", "rub": "RUB", "ruble": "RUB",
    "cny": "CNY", "yuan": "CNY", "sar": "SAR", "riyal": "SAR", "aed": "AED", "dirhem": "AED",
    "cad": "CAD", "aud": "AUD", "sek": "SEK", "nok": "NOK", "dkk": "DKK", "pln": "PLN", "azn": "AZN",
    "gel": "GEL", "inr": "INR", "rupi": "INR", "krw": "KRW", "won": "KRW", "kwd": "KWD", "qar": "QAR",
}
CONNECT = r"(?:to|in|into|->|=>|=|>|kaç|kac|ne\s*eder|ka[çc]\s*eder|olarak|cinsinden)"
NUM = r"([\d]+(?:[.,]\d+)*(?:[.,]\d+)?)"
QUERY_RE = re.compile(rf"^\s*{NUM}\s*([^\d\s]\S*)\s*(?:{CONNECT}\s+)?([^\d\s]\S*)?\s*\??\s*$", re.I)


def _num(s):
    s = s.strip()
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    return float(s)


def _clean_unit(u):
    u = (u or "").strip().lower().rstrip("?.").replace(" ", "")
    for suf in ("'a", "'e", "'ya", "'ye", "a", "e"):  # "dolara", "tl'ye"
        pass
    return u


def _strip_suffix(u, table):
    if u in table:
        return u
    for k in sorted(table, key=len, reverse=True):
        if len(k) >= 2 and u.startswith(k) and len(u) - len(k) <= 3:
            return k  # "dolara", "tl'ye", "euroya"
    return None


def fmt(v):
    if v == 0:
        return "0"
    a = abs(v)
    if a >= 1e6:
        s = f"{v:,.0f}"
    elif a >= 100:
        s = f"{v:,.2f}"
    elif a >= 1:
        s = f"{v:,.3f}"
    else:
        s = f"{v:.6g}"
    s = s.rstrip("0").rstrip(".") if "." in s else s
    s = s.replace(",", " ")
    from .i18n import lang
    return s.replace(".", ",") if lang() == "tr" else s


def convert_units(value, src, dst):
    if src in TEMPS and (dst in TEMPS or dst is None):
        a, b = TEMPS[src], TEMPS.get(dst) or ("F" if TEMPS[src] == "C" else "C")
        c = value if a == "C" else (value - 32) * 5 / 9 if a == "F" else value - 273.15
        out = c if b == "C" else c * 9 / 5 + 32 if b == "F" else c + 273.15
        return out, "°" + b if b != "K" else "K", ("°" + a if a != "K" else "K")
    if src not in UNITS:
        return None
    if dst is None:
        dst = DEFAULT_TARGET.get(src)
        if dst is None:
            return None
    if dst not in UNITS or UNITS[dst][0] != UNITS[src][0]:
        return None
    out = value * UNITS[src][1] / UNITS[dst][1]
    return out, PRETTY.get(dst, dst), PRETTY.get(src, src)


class Converter(QObject):
    rates_ready = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.cache = JsonStore("rates.json", {"ts": 0, "base": "USD", "rates": {}})
        self._busy = False

    # ------------------------------------------------------------ kurlar
    def rates(self):
        d = self.cache.data
        if time.time() - d.get("ts", 0) > 6 * 3600 or not d.get("rates"):
            self.refresh()
        return d.get("rates") or None

    def refresh(self):
        if self._busy:
            return
        self._busy = True
        threading.Thread(target=self._fetch, daemon=True).start()

    def _fetch(self):
        rates = None
        for url, pick in (("https://open.er-api.com/v6/latest/USD", lambda d: d.get("rates")),
                          ("https://api.frankfurter.dev/v1/latest?base=USD", lambda d: dict(d.get("rates", {}), USD=1.0)),
                          ("https://api.frankfurter.app/latest?from=USD", lambda d: dict(d.get("rates", {}), USD=1.0))):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mercan"})
                with urllib.request.urlopen(req, timeout=10) as r:  # noqa: S310 - sabit adresler
                    rates = pick(json.loads(r.read(2 * 1024 * 1024).decode("utf-8")))
                if rates:
                    break
            except Exception:
                continue
        self._busy = False
        if rates:
            self.cache.data = {"ts": time.time(), "base": "USD", "rates": rates}
            self.cache.save()
            self.rates_ready.emit()

    # ------------------------------------------------------------ sorgu
    def query(self, text):
        """Donus: (sonuc_metni, kopyalanacak_deger, aciklama) ya da None.
        aciklama == 'loading' ise kurlar henuz yuklenmedi."""
        if len(text) > 80:
            return None
        m = QUERY_RE.match(text.replace("’", "'"))
        if not m:
            return None
        try:
            value = _num(m.group(1))
        except ValueError:
            return None
        su, du = _clean_unit(m.group(2)), _clean_unit(m.group(3))
        # para birimi
        sc = _strip_suffix(su, CUR_ALIASES) or (su.upper() if len(su) == 3 and su.isalpha() else None)
        if sc:
            src = CUR_ALIASES.get(sc, sc.upper())
            dst = None
            if du:
                dk = _strip_suffix(du, CUR_ALIASES)
                dst = CUR_ALIASES.get(dk) if dk else (du.upper() if len(du) == 3 and du.isalpha() else None)
            if dst is None:
                dst = "USD" if src == "TRY" else "TRY"
            rates = self.rates()
            if not rates:
                return (f"{fmt(value)} {src} → …", None, "loading")
            if src not in rates or dst not in rates:
                if su in UNITS or su in TEMPS:
                    pass
                else:
                    return None
            else:
                out = value / rates[src] * rates[dst]
                unit_rate = rates[dst] / rates[src]
                return (f"{fmt(value)} {src} = {fmt(out)} {dst}", fmt(out),
                        f"1 {src} = {fmt(unit_rate)} {dst}")
        # birim
        sk = su if (su in UNITS or su in TEMPS) else _strip_suffix(su, {**UNITS, **TEMPS})
        if not sk:
            return None
        dk = None
        if du:
            dk = du if (du in UNITS or du in TEMPS) else _strip_suffix(du, {**UNITS, **TEMPS})
            if not dk:
                return None
        r = convert_units(value, sk, dk)
        if not r:
            return None
        out, du_name, su_name = r
        return (f"{fmt(value)} {su_name} = {fmt(out)} {du_name}", fmt(out), "unit")
