"""One timer tile, and the state styling it shares with strip pills."""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from .. import theme
from ..timers import Timer, fmt_hms
from . import paint
from .paint import clock


@dataclass(frozen=True)
class Look:
    state: str
    fill: QColor
    time_color: QColor
    name_color: QColor
    icon: str
    icon_color: QColor
    outline: QColor | None
    time: str
    detail: str
    bar: float | None          # fraction left, None for no bar
    bar_color: QColor | None
    track: QColor | None

    def key(self, bar_px: float) -> tuple:
        bar = None if self.bar is None else round(self.bar * bar_px * 2)
        return (self.state, self.fill.rgba(), self.time, self.detail, bar, self.name_color.rgba())


def look(t: Timer, now: float, pulse: float) -> Look:
    st = t.state
    c = theme.base(t.color)
    ink, text, muted, tile = QColor(theme.INK), QColor(theme.TEXT), QColor(theme.MUTED), QColor(theme.TILE)
    down = t.mode == "down"
    shown = t.shown_s(now)
    detail = ""
    if down and st in ("running", "paused") and t.target < 3600 and t.remaining(now) < 3600:
        detail = f"of {fmt_hms(t.target)}"
    bar = t.fraction_left(now) if down and st != "ended" else None
    track = QColor(*theme.BAR_TRACK_IDLE)
    if st == "running":
        return Look(st, c, ink, ink, "pause", ink, None, fmt_hms(shown), detail, bar, ink,
                    theme.ink(theme.BAR_TRACK_RUNNING_ALPHA))
    if st == "ended":
        fill = paint.mix(c, theme.highlight(t.color), pulse)
        return Look(st, fill, ink, ink, "check", ink, None, "Done", clock(t.ended_at), None, None, None)
    if st == "paused":
        return Look(st, tile, c, text, "play", c, c, fmt_hms(shown), detail, bar, c, track)
    return Look(st, tile, muted, text, "play", c, None, fmt_hms(shown), "", bar, c, track)


class TileWidget(QWidget):
    toggled = Signal()
    reset = Signal()
    settings = Signal()

    M = theme.FOCUS_RING + theme.FOCUS_GAP  # room for the focus ring

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(theme.TILE_W + 2 * self.M, theme.TILE_H + 2 * self.M)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setMouseTracking(True)
        self.timer: Timer | None = None
        self.look: Look | None = None
        self._key = None
        self._hover = False
        self._press: QPointF | None = None
        self._from: Look | None = None
        self._fade = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=theme.FADE_MS)
        self._fade.setEasingCurve(QEasingCurve.Type.InOutQuad)
        self._fade.valueChanged.connect(self.update)

    @property
    def rect_(self) -> QRectF:
        return QRectF(self.M, self.M, theme.TILE_W, theme.TILE_H)

    def more_rect(self) -> QRectF:
        r = self.rect_
        x = r.right() - theme.MORE_RIGHT - theme.ICON
        h = theme.HIT_SLOP
        return QRectF(x - h, r.top() + theme.ICON_INSET - h, theme.ICON + 2 * h, theme.ICON + 2 * h)

    def refresh(self, t: Timer, now: float, pulse: float) -> None:
        self.timer = t
        new = look(t, now, pulse)
        key = new.key(theme.TILE_W - 2 * theme.TILE_INSET) + (t.name,)
        if key == self._key:
            return
        if self.look is not None and self.look.state != new.state and new.state != "ended":
            self._from = self.look
            self._fade.stop()
            self._fade.start()
        self.look, self._key = new, key
        self.setAccessibleName(f"{t.name}, {new.state}, {new.time}")
        self.update()

    # painting
    def paintEvent(self, _):
        if not self.look or not self.timer:
            return
        L, r, I = self.look, self.rect_, theme.TILE_INSET
        k = self._fade.currentValue() if self._fade.state() == QVariantAnimation.State.Running else 1.0
        fill = paint.mix(self._from.fill, L.fill, k) if self._from and k < 1 else L.fill
        time_c = paint.mix(self._from.time_color, L.time_color, k) if self._from and k < 1 else L.time_color
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(fill)
        p.drawRoundedRect(r, theme.TILE_RADIUS, theme.TILE_RADIUS)
        if L.outline is not None:
            w = theme.PAUSED_OUTLINE
            p.setPen(QPen(L.outline, w))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r.adjusted(w / 2, w / 2, -w / 2, -w / 2),
                              theme.TILE_RADIUS - w / 2, theme.TILE_RADIUS - w / 2)
        if self.hasFocus() or self.property("demoFocus"):
            g = theme.FOCUS_GAP + theme.FOCUS_RING / 2
            p.setPen(QPen(QColor(theme.TEXT), theme.FOCUS_RING))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r.adjusted(-g, -g, g, g), theme.TILE_RADIUS + g, theme.TILE_RADIUS + g)

        paint.text(p, theme.font("strong"), L.name_color, r.left() + I, r.top() + theme.NAME_TOP,
                   theme.NAME_H, self.timer.name, width=theme.TILE_W - I - theme.NAME_RIGHT)
        icon_x = r.right() - theme.ICON_INSET - theme.ICON
        paint.icon(p, L.icon, icon_x, r.top() + theme.ICON_INSET, L.icon_color)
        if self._hover:
            more_c = QColor(theme.INK) if L.state in ("running", "ended") else QColor(theme.MUTED)
            paint.icon(p, "more", r.right() - theme.MORE_RIGHT - theme.ICON, r.top() + theme.ICON_INSET, more_c)

        paint.text(p, theme.font("tile_time"), time_c, r.left() + I,
                   r.bottom() - theme.TIME_BOTTOM - theme.TIME_H, theme.TIME_H, L.time)
        if L.detail:
            dc = QColor(theme.INK) if L.state in ("running", "ended") else QColor(theme.MUTED)
            paint.text(p, theme.font("label"), dc, r.right() - I,
                       r.bottom() - theme.DETAIL_BOTTOM - theme.DETAIL_H, theme.DETAIL_H, L.detail, "right")
        if L.bar is not None:
            bw = theme.TILE_W - 2 * I
            y = r.bottom() - theme.BAR_BOTTOM - theme.BAR_H
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(L.track)
            p.drawRoundedRect(QRectF(r.left() + I, y, bw, theme.BAR_H), theme.BAR_RADIUS, theme.BAR_RADIUS)
            if L.bar > 0:
                p.setBrush(L.bar_color)
                p.drawRoundedRect(QRectF(r.left() + I, y, max(theme.BAR_H, bw * L.bar), theme.BAR_H),
                                  theme.BAR_RADIUS, theme.BAR_RADIUS)
        p.end()

    # input
    def enterEvent(self, e):
        self._hover = True
        self.update()

    def leaveEvent(self, e):
        self._hover = False
        self.update()

    def focusInEvent(self, e):
        self.update()

    def focusOutEvent(self, e):
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._press = e.position()

    def mouseMoveEvent(self, e):
        if self._press is not None and (e.position() - self._press).manhattanLength() > QApplication.startDragDistance():
            self._press = None
            self.window().windowHandle().startSystemMove()

    def mouseReleaseEvent(self, e):
        if self._press is None or e.button() != Qt.MouseButton.LeftButton:
            return
        self._press = None
        if not self.rect_.contains(e.position()):
            return
        if self._hover and self.more_rect().contains(e.position()):
            self.settings.emit()
        else:
            self.toggled.emit()

    def contextMenuEvent(self, e):
        self.menu().exec(e.globalPos())

    def menu(self) -> QMenu:
        m = QMenu(self)
        running = self.look is not None and self.look.state == "running"
        ended = self.look is not None and self.look.state == "ended"
        m.addAction("Dismiss" if ended else "Pause" if running else "Start", self.toggled.emit)
        m.addAction("Reset", self.reset.emit)
        m.addSeparator()
        m.addAction("Settings", self.settings.emit)
        return m

    def keyPressEvent(self, e):
        k = e.key()
        if k == Qt.Key.Key_Space:
            self.toggled.emit()
        elif k == Qt.Key.Key_R:
            self.reset.emit()
        elif k == Qt.Key.Key_E:
            self.settings.emit()
        else:
            super().keyPressEvent(e)
