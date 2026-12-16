import urllib.parse

import uuid

from PyQt6.QtCore import Qt, QSize, QTimer
from PyQt6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLineEdit, QToolButton, QPushButton,
                             QButtonGroup, QStackedWidget, QTextBrowser, QPlainTextEdit, QComboBox)

from .. import theme, system
from ..favicons import tile_icon
from ..i18n import t
from . import muted

# ad, adres, logo alan adi, yedek renk, soru adresi (None = panoya kopyala)
SERVICES = [
    ("ChatGPT", "https://chatgpt.com/", "chatgpt.com", "#10A37F", "https://chatgpt.com/?q={q}"),
    ("Claude", "https://claude.ai/new", "claude.ai", "#D97757", "https://claude.ai/new?q={q}"),
    ("Gemini", "https://gemini.google.com/app", "gemini.google.com", "#4F7DF3", None),
    ("Perplexity", "https://www.perplexity.ai/", "perplexity.ai", "#20808D", "https://www.perplexity.ai/search?q={q}"),
    ("Copilot", "https://copilot.microsoft.com/", "copilot.microsoft.com", "#3B82F6", "https://copilot.microsoft.com/?q={q}"),
    ("Grok", "https://grok.com/", "grok.com", "#4B5563", "https://grok.com/?q={q}"),
    ("DeepSeek", "https://chat.deepseek.com/", "deepseek.com", "#4D6BFE", None),
    ("Meta AI", "https://www.meta.ai/", "meta.ai", "#A855F7", None),
    ("Mistral", "https://chat.mistral.ai/chat", "mistral.ai", "#F97316", "https://chat.mistral.ai/chat?q={q}"),
    ("Qwen", "https://chat.qwen.ai/", "chat.qwen.ai", "#6366F1", None),
    ("Kimi", "https://www.kimi.com/", "kimi.com", "#111827", None),
    ("NotebookLM", "https://notebooklm.google.com/", "notebooklm.google.com", "#64748B", None),
    ("Poe", "https://poe.com/", "poe.com", "#8B5CF6", None),
    ("HuggingChat", "https://huggingface.co/chat/", "huggingface.co", "#F59E0B", None),
]


class LauncherView(QWidget):
    def __init__(self, ctx, panel):
        super().__init__()
        self.ctx = ctx
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)
        self.prompt = QLineEdit()
        self.prompt.setPlaceholderText(t("ai.placeholder"))
        self.prompt.setMinimumHeight(38)
        self.prompt.returnPressed.connect(lambda: self._open(SERVICES[0]))
        lay.addWidget(self.prompt)
        grid = QGridLayout()
        grid.setSpacing(8)
        self.buttons = {}
        for i, svc in enumerate(SERVICES):
            name = svc[0]
            b = QToolButton()
            b.setProperty("tile", True)
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            b.setIconSize(QSize(36, 36))
            b.setText(name)
            b.setFont(theme.ui_font(10))
            b.setFixedSize(90, 80)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, s=svc: self._open(s))
            grid.addWidget(b, i // 7, i % 7)
            self.buttons[svc[2]] = (b, svc)
            self._set_icon(svc[2])
        lay.addLayout(grid)
        lay.addStretch(1)
        ctx.favicons.loaded.connect(self._set_icon)
        ctx.favicons.ensure([s[2] for s in SERVICES])

    def _set_icon(self, domain):
        if domain in self.buttons:
            b, svc = self.buttons[domain]
            b.setIcon(tile_icon(domain, theme.letter_badge(svc[0][0], svc[3], 36, 10)))

    def _open(self, svc):
        _, url, _, _, qurl = svc
        q = self.prompt.text().strip()
        copied = False
        if q:
            if qurl:
                url = qurl.format(q=urllib.parse.quote(q))
            else:
                QGuiApplication.clipboard().setText(q)
                copied = True
        system.open_target(url)
        self.prompt.clear()
        self.ctx.island.collapse(force=True)
        if copied:
            self.ctx.island.peek(t("ai.copied"))


# ====================================================================== sor
class AskView(QWidget):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.history = []
        self.pending = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        self.view = SafeBrowser()
        self.view.setStyleSheet(f"QTextBrowser{{background: {theme.ov(12)}; border: none; border-radius: 12px;"
                                f" padding: 10px; color: {theme.TEXT};}}")
        lay.addWidget(self.view, 1)
        row = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText(t("ask.placeholder"))
        self.input.setMinimumHeight(38)
        self.input.returnPressed.connect(self.send)
        row.addWidget(self.input, 1)
        copy = QPushButton(t("ask.copy"))
        copy.clicked.connect(self._copy)
        new = QPushButton(t("ask.new"))
        new.clicked.connect(self.reset)
        row.addWidget(copy)
        row.addWidget(new)
        lay.addLayout(row)
        self.note = muted("", 10)
        lay.addWidget(self.note)
        ctx.ai.answered.connect(self._answered)
        ctx.ai.failed.connect(self._failed)
        self.reset()

    def focus(self):
        self.input.setFocus()

    def reset(self):
        self.history = []
        self.pending = None
        self._render()

    def _render(self, thinking=False, error=None):
        from ..ai_client import api_key, KEY_PAGE
        if not api_key():
            self.view.setHtml(f"<p style='color:{theme.MUTED}'>{t('ask.no_key')}</p>"
                              f"<p><a href='{KEY_PAGE}' style='color:{theme.ACCENT}'>{t('ask.get_key')}</a></p>")
            self.note.setText("")
            return
        md = []
        for role, text in self.history:
            if role == "user":
                md.append(f"**{t('ask.you')}:** {text}")
            else:
                md.append(text)
        if thinking:
            md.append(f"*{t('ask.thinking')}*")
        if error:
            md.append(f"*{t('ask.error')}: {error}*")
        if not md:
            md.append(f"*{t('ask.hello')}*")
        self.view.setMarkdown("\n\n---\n\n".join(md))
        self.view.verticalScrollBar().setValue(self.view.verticalScrollBar().maximum())
        model = self.ctx.ai._model or ""
        self.note.setText(f"Gemini · {model}" if model else "Gemini")

    def send(self):
        q = self.input.text().strip()
        if not q or self.pending:
            return
        self.input.clear()
        self.history.append(("user", q))
        self.pending = uuid.uuid4().hex
        self._render(thinking=True)
        system = t("ask.system")
        self.ctx.ai.generate(self.pending, self.history[-12:], system)

    def _answered(self, rid, text):
        if rid != self.pending:
            return
        self.pending = None
        self.history.append(("model", text))
        self._render()

    def _failed(self, rid, err):
        if rid != self.pending:
            return
        self.pending = None
        self.history.pop()
        self._render(error=t("ask.no_key") if err == "no_key" else err)

    def _copy(self):
        last = next((tx for r, tx in reversed(self.history) if r == "model"), "")
        if last:
            QGuiApplication.clipboard().setText(last)


# ====================================================================== cevir
class TranslateView(QWidget):
    def __init__(self, ctx):
        super().__init__()
        from ..ai_client import LANGS
        from ..config import SETTINGS
        from ..i18n import lang
        self.ctx = ctx
        self.pending = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        top = QHBoxLayout()
        idx = 1 if lang() == "tr" else 2
        self.src = QComboBox()
        self.dst = QComboBox()
        for code, tr_, en in LANGS:
            self.src.addItem((tr_, en)[idx - 1], code)
            if code != "auto":
                self.dst.addItem((tr_, en)[idx - 1], code)
        self.src.setCurrentIndex(0)
        dst_default = SETTINGS.data.get("translate_to") or ("en" if lang() == "tr" else "tr")
        self.dst.setCurrentIndex(max(0, self.dst.findData(dst_default)))
        self.dst.currentIndexChanged.connect(lambda: self._save_dst())
        swap = QToolButton()
        swap.setText("⇄")
        swap.setFont(theme.ui_font(16, bold=True))
        swap.clicked.connect(self._swap)
        top.addWidget(self.src, 1)
        top.addWidget(swap)
        top.addWidget(self.dst, 1)
        self.go = QPushButton(t("tr.translate"))
        self.go.setStyleSheet(f"QPushButton{{background: {theme.ACCENT}; color: {theme.on_accent()};}}")
        self.go.clicked.connect(self.run)
        top.addWidget(self.go)
        lay.addLayout(top)
        boxes = QHBoxLayout()
        self.inp = QPlainTextEdit()
        self.inp.setPlaceholderText(t("tr.input"))
        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        self.out.setPlaceholderText(t("tr.output"))
        boxes.addWidget(self.inp, 1)
        boxes.addWidget(self.out, 1)
        lay.addLayout(boxes, 1)
        row = QHBoxLayout()
        self.note = muted("", 10)
        row.addWidget(self.note, 1)
        copy = QPushButton(t("ask.copy"))
        copy.clicked.connect(lambda: QGuiApplication.clipboard().setText(self.out.toPlainText()))
        row.addWidget(copy)
        lay.addLayout(row)
        QShortcut(QKeySequence("Ctrl+Return"), self.inp, activated=self.run)
        ctx.ai.answered.connect(self._done)
        ctx.ai.failed.connect(self._fail)
        self._update_note()

    def _update_note(self):
        from ..ai_client import api_key
        self.note.setText(t("tr.by_gemini") if api_key() else t("tr.by_mymemory"))

    def focus(self):
        self.inp.setFocus()

    def _save_dst(self):
        from ..config import SETTINGS
        SETTINGS.data["translate_to"] = self.dst.currentData()
        SETTINGS.save()

    def _swap(self):
        s, d = self.src.currentData(), self.dst.currentData()
        if s == "auto":
            return
        self.src.setCurrentIndex(self.src.findData(d))
        self.dst.setCurrentIndex(self.dst.findData(s))
        a, b = self.inp.toPlainText(), self.out.toPlainText()
        if b:
            self.inp.setPlainText(b)
            self.out.setPlainText(a)

    def run(self):
        text = self.inp.toPlainText().strip()
        if not text:
            return
        self.pending = uuid.uuid4().hex
        self.out.setPlainText(t("tr.working"))
        self._update_note()
        self.ctx.ai.translate(self.pending, text, self.src.currentData(), self.dst.currentData())

    def _done(self, rid, text):
        if rid == self.pending:
            self.pending = None
            self.out.setPlainText(text)

    def _fail(self, rid, err):
        if rid == self.pending:
            self.pending = None
            self.out.setPlainText(f"{t('ask.error')}: {err}")


# ====================================================================== guvenli goruntuleyici
class SafeBrowser(QTextBrowser):
    """Yapay zeka cevabi guvenilmez metindir: yalnizca http(s) linkleri tarayicida acilir,
    resim/dosya gibi hicbir kaynak yuklenmez (file:// ya da \\\\sunucu yollari dahil)."""

    def __init__(self):
        super().__init__()
        self.setOpenLinks(False)
        self.setOpenExternalLinks(False)
        self.anchorClicked.connect(self._open)

    def loadResource(self, kind, url):
        return None

    @staticmethod
    def _open(url):
        if url.scheme() in ("http", "https") and url.host():
            import webbrowser
            webbrowser.open(url.toString())


# ====================================================================== sekme
class AIPage(QWidget):
    MODES = ("launch", "ask", "translate")

    def __init__(self, ctx, panel):
        super().__init__()
        self.ctx = ctx
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 0, 6, 0)
        lay.setSpacing(8)
        top = QHBoxLayout()
        self.group = QButtonGroup(self)
        for i, key in enumerate(("ai.mode_launch", "ai.mode_ask", "ai.mode_translate")):
            b = QPushButton(t(key))
            b.setProperty("chip", True)
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, k=i: self.set_mode(self.MODES[k]))
            self.group.addButton(b, i)
            top.addWidget(b)
        top.addStretch(1)
        lay.addLayout(top)
        self.stack = QStackedWidget()
        self.launch = LauncherView(ctx, panel)
        self.ask = AskView(ctx)
        self.trans = TranslateView(ctx)
        for w in (self.launch, self.ask, self.trans):
            self.stack.addWidget(w)
        lay.addWidget(self.stack, 1)
        from ..config import SETTINGS
        self.set_mode(SETTINGS.data.get("ai_mode", "launch"), fit=False)

    def mode(self):
        return self.MODES[self.stack.currentIndex()]

    def preferred_height(self):
        return {"launch": 300, "ask": 420, "translate": 340}[self.mode()]

    def set_mode(self, mode, fit=True):
        from ..config import SETTINGS
        i = self.MODES.index(mode) if mode in self.MODES else 0
        self.group.button(i).setChecked(True)
        self.stack.setCurrentIndex(i)
        SETTINGS.data["ai_mode"] = self.MODES[i]
        SETTINGS.save()
        if fit and self.ctx.island:
            self.ctx.island.fit_tab()
        if self.MODES[i] == "ask":
            self.ask._render()
            QTimer.singleShot(50, self.ask.focus)
        elif self.MODES[i] == "translate":
            self.trans._update_note()
            QTimer.singleShot(50, self.trans.focus)

    def on_shown(self):
        if self.mode() == "ask":
            self.ask._render()
            QTimer.singleShot(50, self.ask.focus)
