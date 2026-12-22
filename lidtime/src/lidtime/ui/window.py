"""The widget window: frameless tool window holding the card, strip or settings."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QGuiApplication, QPainter
from PySide6.QtWidgets import QWidget

from .. import theme
from . import paint
from .card import CardView
from .editor import EditorView
from .strip import StripView


class MainWindow(QWidget):
    moved = Signal()
    hidden_to_tray = Signal()

    def __init__(self, on_top: bool = True):
        super().__init__(None)
        self.setWindowTitle(theme.APP_NAME)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._set_flags(on_top)
        self.opacity = 1.0
        self.margins = paint.shadow_margins(theme.CARD_SHADOW)
        self.card, self.strip, self.editor = CardView(self), StripView(self), EditorView(self)
        self.editor.size_changed.connect(self._fit)
        self.page: QWidget = self.card
        self.show_page("card")

    def _set_flags(self, on_top: bool):
        f = Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint
        if on_top:
            f |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(f)

    def set_on_top(self, on: bool):
        visible, pos = self.isVisible(), self.pos()
        self._set_flags(on)
        self.move(pos)
        if visible:
            self.show()

    def set_opacity(self, value: float):
        self.opacity = value
        self.update()

    def show_page(self, name: str):
        anchor = self.content_rect().topLeft() + self.pos() if self.isVisible() else None
        for w in (self.card, self.strip, self.editor):
            w.hide()
        self.page = {"card": self.card, "strip": self.strip, "editor": self.editor}[name]
        self.page.move(self.margins[0], self.margins[1])
        self.page.show()
        self._fit()
        if anchor is not None:
            self.move(anchor - QPoint(self.margins[0], self.margins[1]))
            self.keep_on_screen()

    def _fit(self):
        l, t, r, b = self.margins
        if self.page is self.editor:
            self.editor.adjustSize()
        self.setFixedSize(self.page.width() + l + r, self.page.height() + t + b)
        self.update()

    def content_rect(self) -> QRect:
        return QRect(self.margins[0], self.margins[1], self.page.width(), self.page.height())

    def content_pos(self) -> QPoint:
        return self.pos() + QPoint(self.margins[0], self.margins[1])

    def move_content_to(self, p: QPoint):
        self.move(p - QPoint(self.margins[0], self.margins[1]))
        self.keep_on_screen()

    def keep_on_screen(self):
        r = self.content_rect().translated(self.pos())
        screen = QGuiApplication.screenAt(r.center()) or QGuiApplication.primaryScreen()
        a = screen.availableGeometry()
        x = min(max(r.left(), a.left()), a.right() - r.width() + 1)
        y = min(max(r.top(), a.top()), a.bottom() - r.height() + 1)
        if (x, y) != (r.left(), r.top()):
            self.move(QPoint(x, y) - QPoint(self.margins[0], self.margins[1]))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = self.content_rect()
        radius = self.page.RADIUS
        p.drawPixmap(0, 0, paint.shadow(c.width(), c.height(), radius, theme.CARD_SHADOW,
                                        self.devicePixelRatioF()))
        bg = QColor(theme.CARD)
        bg.setAlphaF(self.opacity)
        if self.opacity < 1:  # keep the shadow from darkening a see-through card
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(QRectF(c), radius, radius)
        p.end()

    def moveEvent(self, e):
        self.moved.emit()

    def closeEvent(self, e):
        e.ignore()
        self.hide()
        self.hidden_to_tray.emit()
