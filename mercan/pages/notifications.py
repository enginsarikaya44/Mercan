import datetime as dt
import time

from PyQt6.QtCore import Qt, QTimer, QSize
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QPushButton, QListWidget,
                             QListWidgetItem, QMenu)

from .. import theme
from ..i18n import t
from ..stores import parse_reminder
from . import muted, header


def remaining(ts):
    s = max(0, int(ts - time.time()))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


class NotificationsPage(QWidget):
    def __init__(self, ctx, panel):
        super().__init__()
        self.ctx = ctx
        self.nc = ctx.notes_center
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 2, 4, 0)
        lay.setSpacing(8)

        row = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText(t("notif.placeholder"))
        self.input.returnPressed.connect(self._add)
        row.addWidget(self.input, 1)
        add = QPushButton(t("notif.add"))
        add.clicked.connect(self._add)
        row.addWidget(add)
        for m in (5, 15, 25):
            b = QPushButton(f"⏱ {m}")
            b.setToolTip(f"{t('notif.timer')} {m} min")
            b.clicked.connect(lambda _=False, mm=m: self._timer(mm))
            row.addWidget(b)
        lay.addLayout(row)
        self.feedback = muted("", 11)
        lay.addWidget(self.feedback)

        cols = QHBoxLayout()
        left = QVBoxLayout()
        left.addWidget(header(t("notif.upcoming")))
        self.upcoming = QListWidget()
        self.upcoming.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.upcoming.customContextMenuRequested.connect(self._menu)
        self.upcoming.itemDoubleClicked.connect(lambda i: self.nc.cancel(i.data(Qt.ItemDataRole.UserRole)))
        left.addWidget(self.upcoming, 1)
        cols.addLayout(left, 1)

        right = QVBoxLayout()
        hr = QHBoxLayout()
        hr.addWidget(header(t("notif.history")))
        hr.addStretch(1)
        clear = QPushButton(t("notif.clear"))
        clear.clicked.connect(self.nc.clear_history)
        hr.addWidget(clear)
        right.addLayout(hr)
        self.history = QListWidget()
        right.addWidget(self.history, 1)
        cols.addLayout(right, 1)
        lay.addLayout(cols, 1)

        self.nc.changed.connect(self.refresh)
        self._tick = QTimer(self, interval=1000, timeout=self._update_times)
        self.refresh()

    def on_shown(self):
        self.refresh()
        self._tick.start()

    def hideEvent(self, e):
        self._tick.stop()
        super().hideEvent(e)

    def _add(self):
        r = parse_reminder(self.input.text())
        if not r:
            self.feedback.setText(t("notif.bad"))
            return
        when, msg = r
        self.nc.add_reminder(when, msg)
        self.feedback.setText(t("notif.added", when=dt.datetime.fromtimestamp(when).strftime("%d.%m %H:%M")))
        self.input.clear()

    def _timer(self, m):
        self.nc.add_timer(m)
        self.feedback.setText(t("notif.added", when=dt.datetime.fromtimestamp(time.time() + m * 60).strftime("%H:%M")))

    def refresh(self):
        self.upcoming.clear()
        for r in self.nc.reminders:
            it = QListWidgetItem(theme.glyph_icon("timer" if r.get("kind") == "timer" else "notifications",
                                                  theme.ACCENT_2), "")
            it.setData(Qt.ItemDataRole.UserRole, r["id"])
            it.setData(Qt.ItemDataRole.UserRole + 1, r)
            it.setSizeHint(QSize(0, 54))
            self.upcoming.addItem(it)
        self._update_times()
        self.history.clear()
        if not self.nc.history:
            it = QListWidgetItem(t("notif.empty"))
            it.setFlags(Qt.ItemFlag.NoItemFlags)
            self.history.addItem(it)
        for h in self.nc.history:
            when = dt.datetime.fromtimestamp(h["ts"]).strftime("%d.%m %H:%M")
            body = f"\n{h['body']}" if h.get("body") else ""
            it = QListWidgetItem(f"{h['title']}{body}\n{when}")
            self.history.addItem(it)

    def _update_times(self):
        for i in range(self.upcoming.count()):
            it = self.upcoming.item(i)
            r = it.data(Qt.ItemDataRole.UserRole + 1)
            clock = dt.datetime.fromtimestamp(r["when"]).strftime("%H:%M")
            it.setText(f"{r['text']}\n{clock}  ·  {remaining(r['when'])}")

    def _menu(self, pos):
        it = self.upcoming.itemAt(pos)
        if not it:
            return
        m = QMenu(self)
        m.addAction(t("notif.cancel"), lambda: self.nc.cancel(it.data(Qt.ItemDataRole.UserRole)))
        m.exec(self.upcoming.mapToGlobal(pos))
