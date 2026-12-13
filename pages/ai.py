import urllib.parse

from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QGridLayout, QLineEdit, QToolButton

from .. import theme, system
from ..favicons import tile_icon
from ..i18n import t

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


class AIPage(QWidget):
    def __init__(self, ctx, panel):
        super().__init__()
        self.ctx = ctx
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 4, 6, 0)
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
