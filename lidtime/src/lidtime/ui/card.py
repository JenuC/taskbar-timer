"""Full card: header with opened / back-on times, and four tiles."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QApplication, QToolTip, QWidget

from .. import theme
from ..timers import Timer
from . import paint
from .tile import TileWidget


class Draggable(QWidget):
    """Moves the window when dragged; double-click emits `flip`."""
    flip = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._press: QPointF | None = None

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._press = e.position()

    def mouseMoveEvent(self, e):
        if self._press is not None and (e.position() - self._press).manhattanLength() > QApplication.startDragDistance():
            self._press = None
            self.window().windowHandle().startSystemMove()

    def mouseReleaseEvent(self, e):
        self._press = None

    def mouseDoubleClickEvent(self, e):
        if self.in_header(e.position()):
            self.flip.emit()

    def in_header(self, pos: QPointF) -> bool:
        return True


class CardView(Draggable):
    toggled = Signal(int)
    reset = Signal(int)
    settings = Signal(int)
    RADIUS = theme.CARD_RADIUS

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(theme.CARD_W, theme.CARD_H)
        self.opened, self.back_on, self.opened_tip = "", "", ""
        self.tiles: list[TileWidget] = []
        P, G, M = theme.CARD_PAD, theme.GAP, TileWidget.M
        top = P + self.header_h()
        for i in range(4):
            t = TileWidget(self)
            row, col = divmod(i, 2)
            t.move(P + col * (theme.TILE_W + G) - M, top + row * (theme.TILE_H + G) - M)
            t.toggled.connect(lambda i=i: self.toggled.emit(i))
            t.reset.connect(lambda i=i: self.reset.emit(i))
            t.settings.connect(lambda i=i: self.settings.emit(i))
            self.tiles.append(t)
        for a, b in zip(self.tiles, self.tiles[1:]):
            QWidget.setTabOrder(a, b)

    @staticmethod
    def header_h() -> int:
        return theme.HEADER_TOP + theme.HEADER_LABEL_H + theme.HEADER_VALUE_H + theme.HEADER_BOTTOM

    def column_x(self, col: int) -> float:
        return theme.CARD_PAD + col * (theme.TILE_W + theme.GAP) + theme.TILE_INSET

    def in_header(self, pos) -> bool:
        return pos.y() < theme.CARD_PAD + self.header_h()

    def set_header(self, opened: str, back_on: str, opened_tip: str) -> None:
        if (opened, back_on, opened_tip) != (self.opened, self.back_on, self.opened_tip):
            self.opened, self.back_on, self.opened_tip = opened, back_on, opened_tip
            self.update(0, 0, self.width(), theme.CARD_PAD + self.header_h())

    def refresh(self, timers: list[Timer], now: float, pulse: float) -> None:
        for tile, t in zip(self.tiles, timers):
            tile.refresh(t, now, pulse)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        top = theme.CARD_PAD + theme.HEADER_TOP
        for col, (label, value) in enumerate((("Laptop opened", self.opened), ("Back on for", self.back_on))):
            x = self.column_x(col)
            paint.text(p, theme.font("label"), QColor(theme.MUTED), x, top, theme.HEADER_LABEL_H, label)
            paint.text(p, theme.font("header_value"), QColor(theme.TEXT), x, top + theme.HEADER_LABEL_H,
                       theme.HEADER_VALUE_H, value or "–")
        p.end()

    def event(self, e):
        if e.type() == e.Type.ToolTip:
            pos = e.position() if hasattr(e, "position") else QPointF(e.pos())
            if self.in_header(pos) and pos.x() < theme.CARD_W / 2 and self.opened_tip:
                QToolTip.showText(e.globalPos(), self.opened_tip, self)
            else:
                QToolTip.hideText()
            return True
        return super().event(e)
