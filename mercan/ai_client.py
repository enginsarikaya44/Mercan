"""Gemini API ile soru-cevap ve ceviri. Anahtar yoksa ceviri MyMemory ile (anahtarsiz) yapilir.

Model adi sabit degil: Gemini model adlari sik degistigi icin anahtarla erisilebilen modeller
listelenir ve en yeni 'flash' modeli secilir (Ayarlar > Yapay zeka'dan degistirilebilir).
"""
import json
import re
import threading
import urllib.parse
import urllib.request

from PyQt6.QtCore import QObject, pyqtSignal

from .config import SETTINGS

BASE = "https://generativelanguage.googleapis.com/v1beta"
FALLBACK_MODELS = ["gemini-flash-latest", "gemini-2.5-flash"]
KEY_PAGE = "https://aistudio.google.com/apikey"

LANGS = [("auto", "Otomatik", "Auto-detect"), ("tr", "Türkçe", "Turkish"), ("en", "İngilizce", "English"),
         ("de", "Almanca", "German"), ("fr", "Fransızca", "French"), ("es", "İspanyolca", "Spanish"),
         ("it", "İtalyanca", "Italian"), ("ru", "Rusça", "Russian"), ("ar", "Arapça", "Arabic"),
         ("ja", "Japonca", "Japanese"), ("zh", "Çince", "Chinese"), ("ko", "Korece", "Korean"),
         ("nl", "Felemenkçe", "Dutch"), ("pt", "Portekizce", "Portuguese"), ("az", "Azerbaycanca", "Azerbaijani")]
LANG_EN = {c: en for c, _, en in LANGS}


def api_key():
    from .config import unprotect
    enc = SETTINGS.data.get("gemini_key_enc")
    if enc:
        return (unprotect(enc) or "").strip()
    plain = (SETTINGS.data.get("gemini_key") or "").strip()
    if plain:                       # eski surumden kalan acik anahtari sifreliye tasi
        set_api_key(plain)
    return plain


def set_api_key(key):
    from .config import protect
    key = (key or "").strip()
    SETTINGS.data.pop("gemini_key", None)
    if key:
        SETTINGS.data["gemini_key_enc"] = protect(key)
    else:
        SETTINGS.data.pop("gemini_key_enc", None)
    SETTINGS.save()


def _request(url, body=None, key=None, timeout=60):
    headers = {"Content-Type": "application/json", "User-Agent": "Mercan"}
    if key:
        headers["x-goog-api-key"] = key
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 - sabit Google adresi
            return json.loads(r.read(8 * 1024 * 1024).decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read().decode("utf-8")).get("error", {}).get("message", "")
        except Exception:
            msg = ""
        raise RuntimeError(f"HTTP {e.code}: {msg[:200]}") from None


def _version_key(name):
    nums = [int(n) for n in re.findall(r"\d+", name)]
    return nums + [0] * (4 - len(nums))


def list_models(key):
    data = _request(f"{BASE}/models?pageSize=200", key=key)
    out = []
    for m in data.get("models", []):
        name = m.get("name", "").replace("models/", "")
        if "generateContent" not in m.get("supportedGenerationMethods", []):
            continue
        if not name.startswith("gemini"):
            continue
        if any(x in name for x in ("image", "tts", "audio", "live", "embedding", "robotics", "computer")):
            continue
        out.append(name)
    return out


def pick_model(models):
    flash = [m for m in models if "flash" in m and "lite" not in m]
    stable = [m for m in flash if not any(x in m for x in ("preview", "exp"))]
    pool = stable or flash or models
    return sorted(pool, key=_version_key)[-1] if pool else None


class AIClient(QObject):
    answered = pyqtSignal(str, str)     # istek_id, metin
    failed = pyqtSignal(str, str)       # istek_id, hata
    models_ready = pyqtSignal(list)

    def __init__(self):
        super().__init__()
        self._model = None

    # ------------------------------------------------------------ model
    def model(self, key):
        chosen = (SETTINGS.data.get("gemini_model") or "auto").strip()
        if chosen and chosen != "auto":
            return chosen
        if self._model:
            return self._model
        cached = SETTINGS.data.get("gemini_model_auto")
        if cached:
            self._model = cached
            return cached
        try:
            self._model = pick_model(list_models(key)) or FALLBACK_MODELS[0]
        except Exception:
            self._model = FALLBACK_MODELS[0]
        SETTINGS.data["gemini_model_auto"] = self._model
        SETTINGS.save()
        return self._model

    def load_models(self):
        key = api_key()

        def work():
            try:
                self.models_ready.emit(list_models(key))
            except Exception:
                self.models_ready.emit([])
        threading.Thread(target=work, daemon=True).start()

    def forget_model(self):
        self._model = None
        SETTINGS.data.pop("gemini_model_auto", None)
        SETTINGS.save()

    # ------------------------------------------------------------ sohbet
    def generate(self, rid, history, system=None):
        """history: [(rol, metin)], rol 'user' ya da 'model'."""
        key = api_key()
        if not key:
            self.failed.emit(rid, "no_key")
            return

        def work():
            try:
                body = {"contents": [{"role": r, "parts": [{"text": tx}]} for r, tx in history]}
                if system:
                    body["systemInstruction"] = {"parts": [{"text": system}]}
                model = self.model(key)
                try:
                    data = _request(f"{BASE}/models/{model}:generateContent", body, key)
                except RuntimeError as e:
                    if "HTTP 404" in str(e) and (SETTINGS.data.get("gemini_model") or "auto") == "auto":
                        self.forget_model()  # model kaldirilmis olabilir: yeniden sec
                        data = _request(f"{BASE}/models/{self.model(key)}:generateContent", body, key)
                    else:
                        raise
                cands = data.get("candidates") or []
                parts = (cands[0].get("content", {}).get("parts") if cands else None) or []
                text = "".join(p.get("text", "") for p in parts).strip()
                if not text:
                    reason = (cands[0].get("finishReason") if cands else None) or \
                        data.get("promptFeedback", {}).get("blockReason", "empty")
                    raise RuntimeError(str(reason))
                self.answered.emit(rid, text)
            except Exception as e:
                self.failed.emit(rid, str(e)[:300])
        threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------------------ ceviri
    def translate(self, rid, text, src, dst):
        text = text.strip()
        if not text:
            return
        if api_key():
            src_txt = "" if src == "auto" else f" from {LANG_EN.get(src, src)}"
            system = (f"You are a translation engine. Translate the user's text{src_txt} into "
                      f"{LANG_EN.get(dst, dst)}. Output only the translation, keep formatting and line breaks.")
            self.generate(rid, [("user", text)], system)
            return

        def work():
            try:
                s = src
                if s == "auto":
                    s = "tr" if re.search(r"[çğıöşüÇĞİÖŞÜ]", text) else "en"
                    if s == dst:
                        s = "en" if dst == "tr" else "tr"
                out = []
                for chunk in _chunks(text, 450):
                    q = urllib.parse.urlencode({"q": chunk, "langpair": f"{s}|{dst}"})
                    data = _request(f"https://api.mymemory.translated.net/get?{q}", timeout=20)
                    out.append(data.get("responseData", {}).get("translatedText", ""))
                self.answered.emit(rid, " ".join(out).strip())
            except Exception as e:
                self.failed.emit(rid, str(e)[:300])
        threading.Thread(target=work, daemon=True).start()


def _chunks(text, n):
    parts, cur = [], ""
    for sent in re.split(r"(?<=[.!?\n])\s+", text):
        if len(cur) + len(sent) + 1 > n and cur:
            parts.append(cur)
            cur = ""
        while len(sent) > n:
            parts.append(sent[:n])
            sent = sent[n:]
        cur = (cur + " " + sent).strip()
    if cur:
        parts.append(cur)
    return parts
