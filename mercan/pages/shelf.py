import os

from PyQt6.QtCore import Qt, QSize, QFileInfo
from PyQt6.QtGui import QDrag, QGuiApplication
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QListWidget, QListWidgetItem,
                             QListView, QAbstractItemView, QFileIconProvider, QMenu, QLabel)

from .. import theme, system
from ..i18n import t
from . import muted, plain_tip


class ShelfList(QListWidget):
    def __init__(self, store):
        super().__init__()
        self.store = store
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setMovement(QListView.Movement.Static)
        self.setIconSize(QSize(40, 40))
        self.setGridSize(QSize(104, 88))
        self.setWordWrap(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(False)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self.setDefaultDropAction(Qt.DropAction.CopyAction)
        self.setStyleSheet("QListWidget::item{margin:4px; padding:4px;}")

    def supportedDropActions(self):
        return Qt.DropAction.CopyAction | Qt.DropAction.MoveAction

    def mimeTypes(self):
        return ["text/uri-list"]

    def mimeData(self, items):
        return self.store.mime([i.data(Qt.ItemDataRole.UserRole) for i in items])

    def startDrag(self, actions):
        items = self.selectedItems()
        if not items:
            return
        drag = QDrag(self)
        drag.setMimeData(self.mimeData(items))
        drag.setPixmap(items[0].icon().pixmap(40, 40))
        drag.exec(Qt.DropAction.CopyAction | Qt.DropAction.MoveAction, Qt.DropAction.CopyAction)

    def dragEnterEvent(self, e):
        if e.source() is self:
            e.ignore()
        elif e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dragMoveEvent(self, e):
        if e.source() is not self and e.mimeData().hasUrls():
            e.acceptProposedAction()
        else:
            e.ignore()

    def dropEvent(self, e):
        if e.source() is self:
            e.ignore()
            return
        paths = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        self.store.add(paths)
        e.acceptProposedAction()


class DragAllButton(QPushButton):
    def __init__(self, store):
        super().__init__(t("shelf.drag"))
        self.store = store
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def mousePressEvent(self, e):
        if not self.store.paths:
            return
        drag = QDrag(self)
        drag.setMimeData(self.store.mime())
        drag.exec(Qt.DropAction.CopyAction | Qt.DropAction.MoveAction, Qt.DropAction.CopyAction)


class ShelfPage(QWidget):
    def __init__(self, ctx, panel):
        super().__init__()
        self.ctx = ctx
        self.store = ctx.shelf
        self.icons = QFileIconProvider()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 2, 4, 0)
        lay.setSpacing(8)
        top = QHBoxLayout()
        self.count = QLabel()
        self.count.setFont(theme.ui_font(13, bold=True))
        top.addWidget(self.count)
        top.addStretch(1)
        copy = QPushButton(t("shelf.copy"))
        copy.clicked.connect(self._copy)
        top.addWidget(copy)
        top.addWidget(DragAllButton(self.store))
        self.conv_b = QPushButton(t("conv.button"))
        self.conv_b.clicked.connect(self._conv_menu_btn)
        top.addWidget(self.conv_b)
        clear = QPushButton(t("shelf.clear"))
        clear.clicked.connect(self.store.clear)
        top.addWidget(clear)
        lay.addLayout(top)
        self.list = ShelfList(self.store)
        self.list.itemDoubleClicked.connect(lambda i: system.open_target(i.data(Qt.ItemDataRole.UserRole)))
        self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._menu)
        lay.addWidget(self.list, 1)
        self.empty = muted(t("shelf.empty"))
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.empty)
        self.store.changed.connect(self.refresh)
        ctx.files.finished.connect(self.on_converted)
        self.refresh()

    def refresh(self):
        self.list.clear()
        for p in self.store.paths:
            name = os.path.basename(p) or p
            short = name if len(name) <= 22 else name[:19] + "…"
            it = QListWidgetItem(self.icons.icon(QFileInfo(p)), short)
            it.setData(Qt.ItemDataRole.UserRole, p)
            it.setToolTip(plain_tip(p))
            self.list.addItem(it)
        self.count.setText(t("shelf.count", n=len(self.store.paths)))
        self.empty.setVisible(not self.store.paths)

    def _copy(self):
        if self.store.paths:
            QGuiApplication.clipboard().setMimeData(self.store.mime())
            self.ctx.island.collapse(force=True)
            self.ctx.island.peek(t("clip.copied"))

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Delete:
            for i in self.list.selectedItems():
                self.store.remove(i.data(Qt.ItemDataRole.UserRole))
            return
        super().keyPressEvent(e)

    def _menu(self, pos):
        it = self.list.itemAt(pos)
        if not it:
            return
        p = it.data(Qt.ItemDataRole.UserRole)
        m = QMenu(self)
        m.addAction(t("shelf.open"), lambda: system.open_target(p))
        m.addAction(t("shelf.reveal"), lambda: system.reveal_in_folder(p))
        m.addAction(t("shelf.remove"), lambda: self.store.remove(p))
        sel = self._selected() or [p]
        sub = self._build_conv_menu(sel, m)
        if sub is not None:
            m.addSeparator()
            m.addMenu(sub)
        m.exec(self.list.mapToGlobal(pos))

    # ------------------------------------------------------------ donusturme
    def _selected(self):
        return [i.data(Qt.ItemDataRole.UserRole) for i in self.list.selectedItems()]

    def _build_conv_menu(self, paths, parent):
        from ..convert_files import options_for, find_ffmpeg, install_ffmpeg
        opts = options_for(paths)
        sub = QMenu(t("conv.button"), parent)
        if not opts:
            a = sub.addAction(t("conv.none"))
            a.setEnabled(False)
            return sub
        need_ff = any(k.startswith("ff:") for k, _ in opts)
        if need_ff and not find_ffmpeg():
            sub.addAction(t("conv.install_ffmpeg"), install_ffmpeg)
            return sub
        for key, label in opts:
            text = t(label) if label.startswith("conv.") else label
            sub.addAction(text, lambda k=key, ps=list(paths): self._convert(k, ps))
        return sub

    def _conv_menu_btn(self):
        paths = self._selected() or list(self.store.paths)
        if not paths:
            return
        m = self._build_conv_menu(paths, self)
        m.exec(self.conv_b.mapToGlobal(self.conv_b.rect().bottomLeft()))

    def _convert(self, key, paths):
        conv = self.ctx.files
        if conv.run(key, paths):
            self.ctx.island.peek(t("conv.working"))

    def on_converted(self, out, errs):
        if out:
            self.store.add(out)
        if errs:
            msg = errs[0]
            if "ffmpeg_missing" in msg:
                msg = t("conv.install_ffmpeg")
            elif "office_missing" in msg:
                msg = t("conv.office_missing")
            self.ctx.notes_center.notify(t("conv.failed"), msg)
        elif out:
            self.ctx.notes_center.notify(t("conv.done"), ", ".join(os.path.basename(o) for o in out[:3]))
