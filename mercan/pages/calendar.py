import calendar as pycal
import datetime as dt

from PyQt6.QtCore import Qt, QRectF, QSize, pyqtSignal
from PyQt6.QtGui import QPainter, QColor, QPen
from PyQt6.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QLabel, QToolButton, QLineEdit, QListWidget,
                             QListWidgetItem, QMenu)

from .. import theme
from ..i18n import t, MONTHS_LONG, DAYS, DAYS_LONG, lang
from . import muted


class MonthGrid(QWidget):
    picked = pyqtSignal(object)  # dt.date

    def __init__(self, store):
        super().__init__()
        self.store = store
        today = dt.date.today()
        self.year, self.month = today.year, today.month
        self.selected = today
        self.setFixedSize(266, 236)
        self.setMouseTracking(True)
        self._hover = None

    def shift(self, n):
        m = self.month - 1 + n
        self.year += m // 12
        self.month = m % 12 + 1
        self.update()

    def go_today(self):
        today = dt.date.today()
        self.year, self.month, self.selected = today.year, today.month, today
        self.update()
        self.picked.emit(today)

    def _cells(self):
        weeks = pycal.Calendar(firstweekday=0).monthdatescalendar(self.year, self.month)
        while len(weeks) < 6:
            weeks.append([d + dt.timedelta(days=7) for d in weeks[-1]])
        return weeks

    def _geom(self):
        cw, ch = self.width() / 7, (self.height() - 26) / 6
        return cw, ch

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cw, ch = self._geom()
        p.setFont(theme.ui_font(11, bold=True))
        p.setPen(QColor(theme.MUTED))
        for i in range(7):
            p.drawText(QRectF(i * cw, 0, cw, 22), Qt.AlignmentFlag.AlignCenter, DAYS[0 if lang() == "tr" else 1][i][:2])
        marks = self.store.days_with_tasks(self.year, self.month)
        today = dt.date.today()
        for r, week in enumerate(self._cells()):
            for c, d in enumerate(week):
                rect = QRectF(c * cw, 26 + r * ch, cw, ch)
                circ = QRectF(rect.center().x() - 15, rect.center().y() - 15, 30, 30)
                inside = d.month == self.month
                if d == self.selected:
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor(theme.ACCENT))
                    p.drawEllipse(circ)
                elif d == today:
                    p.setPen(QPen(QColor(theme.ACCENT), 1.5))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawEllipse(circ)
                elif self._hover == d:
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(theme.ovc(30))
                    p.drawEllipse(circ)
                if d == self.selected:
                    p.setPen(QColor(theme.on_accent()))
                else:
                    p.setPen(QColor(theme.TEXT if inside else theme.MUTED))
                p.setFont(theme.ui_font(12, bold=(d == today)))
                p.drawText(circ, Qt.AlignmentFlag.AlignCenter, str(d.day))
                if inside and d.day in marks:
                    open_ = any(not x.get("done") for x in marks[d.day])
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor(theme.ACCENT_2 if open_ else theme.MUTED))
                    p.drawEllipse(QRectF(rect.center().x() - 2.5, circ.bottom() - 1, 5, 5))

    def _date_at(self, pos):
        cw, ch = self._geom()
        if pos.y() < 26:
            return None
        r = int((pos.y() - 26) // ch)
        c = int(pos.x() // cw)
        cells = self._cells()
        if 0 <= r < 6 and 0 <= c < 7:
            return cells[r][c]
        return None

    def mouseMoveEvent(self, e):
        d = self._date_at(e.position())
        if d != self._hover:
            self._hover = d
            self.update()

    def leaveEvent(self, e):
        self._hover = None
        self.update()

    def mousePressEvent(self, e):
        d = self._date_at(e.position())
        if d:
            self.selected = d
            if d.month != self.month:
                self.year, self.month = d.year, d.month
            self.update()
            self.picked.emit(d)

    def wheelEvent(self, e):
        self.shift(-1 if e.angleDelta().y() > 0 else 1)


class CalendarPage(QWidget):
    def __init__(self, ctx, panel):
        super().__init__()
        self.ctx = ctx
        self.store = ctx.tasks
        root = QHBoxLayout(self)
        root.setContentsMargins(6, 2, 6, 0)
        root.setSpacing(20)

        left = QVBoxLayout()
        left.setSpacing(4)
        head = QHBoxLayout()
        self.prev = self._nav("‹", lambda: self._shift(-1))
        self.title = QLabel()
        self.title.setFont(theme.ui_font(15, bold=True))
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.next = self._nav("›", lambda: self._shift(1))
        head.addWidget(self.prev)
        head.addWidget(self.title, 1)
        head.addWidget(self.next)
        left.addLayout(head)
        self.grid = MonthGrid(self.store)
        self.grid.picked.connect(self._picked)
        today_b = QToolButton()
        today_b.setText(t("cal.today"))
        today_b.setFont(theme.ui_font(11))
        today_b.setToolTip(t("cal.today"))
        today_b.clicked.connect(self.grid.go_today)
        head.insertWidget(0, today_b)
        left.addWidget(self.grid)
        left.addStretch(1)
        root.addLayout(left)

        right = QVBoxLayout()
        right.setSpacing(6)
        self.day_title = QLabel()
        self.day_title.setFont(theme.ui_font(15, bold=True))
        right.addWidget(self.day_title)
        self.summary = muted("", 11)
        right.addWidget(self.summary)
        self.list = QListWidget()
        self.list.itemChanged.connect(self._item_changed)
        self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._menu)
        right.addWidget(self.list, 1)
        self.empty = muted(t("cal.empty"), 11)
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        right.addWidget(self.empty)
        self.input = QLineEdit()
        self.input.setPlaceholderText(t("cal.placeholder"))
        self.input.returnPressed.connect(self._add)
        right.addWidget(self.input)
        root.addLayout(right, 1)

        self.store.changed.connect(self.refresh)
        self._picked(dt.date.today())

    def _nav(self, txt, fn):
        b = QToolButton()
        b.setText(txt)
        b.setFont(theme.ui_font(18, bold=True))
        b.setFixedSize(30, 30)
        b.clicked.connect(fn)
        return b

    def on_shown(self):
        self.refresh()

    def _shift(self, n):
        self.grid.shift(n)
        self._update_title()

    def _update_title(self):
        self.title.setText(f"{MONTHS_LONG[0 if lang() == 'tr' else 1][self.grid.month - 1]} {self.grid.year}")

    def _picked(self, d):
        self.day = d
        self._update_title()
        self.refresh()

    def refresh(self):
        d = self.day
        names = DAYS_LONG[0 if lang() == "tr" else 1]
        months = MONTHS_LONG[0 if lang() == "tr" else 1]
        if lang() == "tr":
            self.day_title.setText(f"{d.day} {months[d.month - 1]}, {names[d.weekday()]}")
        else:
            self.day_title.setText(f"{names[d.weekday()]}, {months[d.month - 1]} {d.day}")
        tasks = self.store.for_day(d)
        open_n = sum(1 for x in tasks if not x.get("done"))
        self.summary.setText(t("cal.summary", n=open_n, d=len(tasks) - open_n) if tasks else "")
        self.list.blockSignals(True)
        self.list.clear()
        for task in tasks:
            label = (task["time"] + "   " if task.get("time") else "") + task["title"]
            it = QListWidgetItem(label)
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(Qt.CheckState.Checked if task.get("done") else Qt.CheckState.Unchecked)
            it.setData(Qt.ItemDataRole.UserRole, task["id"])
            it.setSizeHint(QSize(0, 36))
            if task.get("done"):
                f = it.font()
                f.setStrikeOut(True)
                it.setFont(f)
                it.setForeground(QColor(theme.MUTED))
            self.list.addItem(it)
        self.list.blockSignals(False)
        self.empty.setVisible(not tasks)
        self.grid.update()

    def _add(self):
        if self.store.add(self.input.text(), self.day):
            self.input.clear()

    def _item_changed(self, it):
        self.store.toggle(it.data(Qt.ItemDataRole.UserRole))

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Delete and self.list.currentItem():
            self.store.delete(self.list.currentItem().data(Qt.ItemDataRole.UserRole))
            return
        super().keyPressEvent(e)

    def _menu(self, pos):
        it = self.list.itemAt(pos)
        if not it:
            return
        m = QMenu(self)
        m.addAction(t("cal.delete"), lambda: self.store.delete(it.data(Qt.ItemDataRole.UserRole)))
        m.exec(self.list.mapToGlobal(pos))
