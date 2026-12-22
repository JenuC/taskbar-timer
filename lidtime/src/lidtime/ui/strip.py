"""Compact strip: back-on duration and four pills."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QApplication, QMenu, QToolTip

from .. import theme
from ..timers import Timer
from . import paint
from .card import Draggable
from .tile import Look, look

TEN_HOURS = 10 * 3600


class StripView(Draggable):
    toggled = Signal(int)
    reset = Signal(int)
    settings = Signal(int)
    RADIUS = theme.STRIP_RADIUS

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(theme.STRIP_W, theme.STRIP_H)
        self.setMouseTracking(True)
        self.back_on, self.long = "", False
        self.timers: list[Timer] = []
        self.looks: list[Look] = []
        self._key = None
        self._hit: int | None = None
        self._long_pills = (False,) * 4

    def pill_rect(self, i: int) -> QRectF:
        x = theme.STRIP_W - theme.STRIP_PAD_R - (4 - i) * theme.PILL_W - (3 - i) * theme.PILL_GAP
        return QRectF(x, (theme.STRIP_H - theme.PILL_H) / 2, theme.PILL_W, theme.PILL_H)

    def pill_at(self, pos) -> int | None:
        return next((i for i in range(4) if self.pill_rect(i).contains(pos)), None)

    def in_header(self, pos) -> bool:
        return self.pill_at(pos) is None

    def set_header(self, back_on: str, long: bool) -> None:
        self.back_on, self.long = back_on, long

    def refresh(self, timers: list[Timer], now: float, pulse: float) -> None:
        self.timers = timers
        self.looks = [look(t, now, pulse) for t in timers]
        key = (self.back_on, self.long, tuple(l.key(0) for l in self.looks),
               tuple(t.shown_s(now) >= TEN_HOURS for t in timers))
        self._long_pills = key[-1]
        if key != self._key:
            self._key = key
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        role = "strip_small" if self.long else "strong"
        lh = theme.line_height(role)
        paint.text(p, theme.font(role), QColor(theme.TEXT), theme.STRIP_PAD_L,
                   (theme.STRIP_H - lh) / 2, lh, self.back_on or "–")
        for i, L in enumerate(self.looks):
            r = self.pill_rect(i)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(L.fill)
            p.drawRoundedRect(r, theme.PILL_RADIUS, theme.PILL_RADIUS)
            if L.outline is not None:
                w = theme.PAUSED_OUTLINE
                p.setPen(QPen(L.outline, w))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(r.adjusted(w / 2, w / 2, -w / 2, -w / 2),
                                  theme.PILL_RADIUS - w / 2, theme.PILL_RADIUS - w / 2)
            role = "strip_small" if self._long_pills[i] else "strong"
            lh = theme.line_height(role)
            paint.text(p, theme.font(role), L.time_color, r.center().x(), r.top() + (r.height() - lh) / 2,
                       lh, L.time, "center")
        p.end()

    def event(self, e):
        if e.type() == e.Type.ToolTip:
            i = self.pill_at(QPointF(e.pos()))
            if i is not None and i < len(self.timers):
                QToolTip.showText(e.globalPos(), self.timers[i].name, self)
            else:
                QToolTip.hideText()
            return True
        return super().event(e)

    def mousePressEvent(self, e):
        self._hit = self.pill_at(e.position()) if e.button() == Qt.MouseButton.LeftButton else None
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._press is not None and (e.position() - self._press).manhattanLength() > QApplication.startDragDistance():
            self._hit = None
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if self._hit is not None and self._hit == self.pill_at(e.position()):
            self.toggled.emit(self._hit)
        self._hit = None
        super().mouseReleaseEvent(e)

    def contextMenuEvent(self, e):
        i = self.pill_at(QPointF(e.pos()))
        if i is None:
            return
        state = self.looks[i].state
        m = QMenu(self)
        m.addAction("Dismiss" if state == "ended" else "Pause" if state == "running" else "Start",
                    lambda: self.toggled.emit(i))
        m.addAction("Reset", lambda: self.reset.emit(i))
        m.addSeparator()
        m.addAction("Settings", lambda: self.settings.emit(i))
        m.exec(e.globalPos())
