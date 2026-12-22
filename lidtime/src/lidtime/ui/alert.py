"""End-of-timer window: one timer, or a list when several have ended."""
from __future__ import annotations

import time
from dataclasses import dataclass

from PySide6.QtCore import QPoint, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QGuiApplication, QPainter
from PySide6.QtWidgets import QPushButton, QWidget

from .. import theme
from ..timers import fmt_hms
from . import paint
from .paint import clock


@dataclass
class Entry:
    index: int
    name: str
    color: str
    target_s: int
    ended_at: float


def detail_line(e: Entry, now: float) -> str:
    s = f"{fmt_hms(e.target_s)} countdown, ended at {clock(e.ended_at)}"
    late = now - e.ended_at
    if late > theme.LATE_S:
        s += f", {int(late // 60)} min ago"
    return s


def _button_style(bg: QColor, fg: QColor, radius: int, pad: int) -> str:
    return (f"QPushButton {{ background: rgba({bg.red()},{bg.green()},{bg.blue()},{bg.alpha()});"
            f" color: {fg.name()}; border: 0; border-radius: {radius}px; padding: 0 {pad}px; }}")


class AlertWindow(QWidget):
    dismiss = Signal(int)
    add5 = Signal(int)
    restart = Signal(int)
    dismiss_all = Signal()

    def __init__(self, pulse):
        super().__init__(None)
        self.pulse = pulse
        self.entries: list[Entry] = []
        self.buttons: list[QPushButton] = []
        self.row_space: list[float] = []   # room left of each row's buttons
        self.margins = paint.shadow_margins(theme.ALERT_SHADOW)
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint
                            | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        pulse.frame.connect(self.update)

    # layout
    @property
    def multi(self) -> bool:
        return len(self.entries) > 1

    def content_size(self) -> tuple[int, int]:
        P = theme.ALERT_PAD
        if not self.multi:
            return theme.ALERT_W, theme.ALERT_H
        rows = len(self.entries)
        row_h = theme.ROW_PAD[0] + theme.ROW_BUTTON_H + theme.ROW_PAD[2]
        h = (P + theme.line_height("header_value") + theme.MULTI_TITLE_GAP + rows * row_h
             + (rows - 1) * theme.ROW_GAP + theme.ALERT_BUTTONS_GAP + theme.BUTTON_H + P)
        return theme.ALERT_W, h

    def content_rect(self) -> QRectF:
        w, h = self.content_size()
        return QRectF(self.margins[0], self.margins[1], w, h)

    def row_rect(self, i: int) -> QRectF:
        c = self.content_rect()
        row_h = theme.ROW_PAD[0] + theme.ROW_BUTTON_H + theme.ROW_PAD[2]
        top = c.top() + theme.ALERT_PAD + theme.line_height("header_value") + theme.MULTI_TITLE_GAP
        return QRectF(c.left() + theme.ALERT_PAD, top + i * (row_h + theme.ROW_GAP),
                      c.width() - 2 * theme.ALERT_PAD, row_h)

    def set_entries(self, entries: list[Entry]) -> None:
        self.entries = list(entries)
        if not self.entries:
            self.hide()
            return
        self.setWindowTitle(self.title())
        self._build_buttons()
        w, h = self.content_size()
        l, t, r, b = self.margins
        self.setFixedSize(w + l + r, h + t + b)
        self.update()

    def title(self) -> str:
        return f"{len(self.entries)} timers are done" if self.multi else f"{self.entries[0].name} is done"

    def _make(self, text: str, role: str, h: int, style: str, slot) -> QPushButton:
        b = QPushButton(text, self)
        b.setFont(theme.font(role))
        b.setFixedHeight(h)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setStyleSheet(style)
        b.clicked.connect(slot)
        b.adjustSize()
        b.show()
        self.buttons.append(b)
        return b

    def _build_buttons(self):
        for b in self.buttons:
            b.deleteLater()
        self.buttons = []
        c = self.content_rect()
        P, ink, text = theme.ALERT_PAD, QColor(theme.INK), QColor(theme.TEXT)
        sec = theme.ink(theme.SECONDARY_BUTTON_ALPHA)
        if not self.multi:
            e = self.entries[0]
            y = c.top() + P + theme.line_height("alert_title") + theme.ALERT_DETAIL_GAP \
                + theme.line_height("alert_detail") + theme.ALERT_BUTTONS_GAP
            x = c.left() + P
            specs = [("Dismiss", _button_style(ink, text, theme.BUTTON_RADIUS, theme.BUTTON_PAD), self.dismiss),
                     ("Add 5 min", _button_style(sec, ink, theme.BUTTON_RADIUS, theme.BUTTON_PAD), self.add5),
                     ("Restart", _button_style(sec, ink, theme.BUTTON_RADIUS, theme.BUTTON_PAD), self.restart)]
            for label, style, sig in specs:
                b = self._make(label, "strong", theme.BUTTON_H, style, lambda _=False, s=sig, i=e.index: s.emit(i))
                b.move(int(x), int(y))
                x += b.width() + theme.BUTTON_GAP
            return
        row_sec = theme.ink(theme.ROW_BUTTON_ALPHA)
        style = _button_style(row_sec, ink, theme.BUTTON_RADIUS, theme.ROW_BUTTON_PAD)
        self.row_space = []
        for i, e in enumerate(self.entries):
            r = self.row_rect(i)
            x = r.right() - theme.ROW_PAD[1]
            y = r.top() + theme.ROW_PAD[0]
            for label, sig in (("Restart", self.restart), ("Add 5 min", self.add5)):
                b = self._make(label, "small_button", theme.ROW_BUTTON_H, style,
                               lambda _=False, s=sig, i=e.index: s.emit(i))
                x -= b.width()
                b.move(int(x), int(y))
                x -= theme.ROW_INNER_GAP
            self.row_space.append(x - r.left() - theme.ROW_PAD[3])
        b = self._make("Dismiss all", "strong", theme.BUTTON_H,
                       _button_style(text, ink, theme.BUTTON_RADIUS, theme.BUTTON_PAD), self.dismiss_all.emit)
        b.move(int(c.left() + P), int(c.bottom() - P - theme.BUTTON_H))

    # showing
    def present(self, near: QPoint | None = None) -> None:
        """Show centred on the screen the widget is on, without taking focus."""
        screen = (QGuiApplication.screenAt(near) if near is not None else None) or QGuiApplication.primaryScreen()
        a = screen.availableGeometry()
        w, h = self.content_size()
        self.move(a.center().x() - w // 2 - self.margins[0], a.center().y() - h // 2 - self.margins[1])
        if not self.isVisible():
            self.show()
        self.raise_()

    def paintEvent(self, _):
        if not self.entries:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        c = self.content_rect()
        p.drawPixmap(0, 0, paint.shadow(int(c.width()), int(c.height()), theme.ALERT_RADIUS,
                                        theme.ALERT_SHADOW, self.devicePixelRatioF()))
        k = self.pulse.value()
        P, ink = theme.ALERT_PAD, QColor(theme.INK)
        p.setPen(Qt.PenStyle.NoPen)
        if not self.multi:
            e = self.entries[0]
            p.setBrush(paint.mix(theme.base(e.color), theme.highlight(e.color), k))
            p.drawRoundedRect(c, theme.ALERT_RADIUS, theme.ALERT_RADIUS)
            y = c.top() + P
            paint.text(p, theme.font("alert_title"), ink, c.left() + P, y, theme.line_height("alert_title"),
                       self.title(), width=c.width() - 2 * P)
            y += theme.line_height("alert_title") + theme.ALERT_DETAIL_GAP
            paint.text(p, theme.font("alert_detail"), ink, c.left() + P, y, theme.line_height("alert_detail"),
                       detail_line(e, time.time()), width=c.width() - 2 * P)
            p.end()
            return
        p.setBrush(QColor(theme.CARD))
        p.drawRoundedRect(c, theme.ALERT_RADIUS, theme.ALERT_RADIUS)
        paint.text(p, theme.font("header_value"), QColor(theme.TEXT), c.left() + P, c.top() + P,
                   theme.line_height("header_value"), self.title())
        for i, e in enumerate(self.entries):
            r = self.row_rect(i)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(paint.mix(theme.base(e.color), theme.highlight(e.color), k))
            p.drawRoundedRect(r, theme.ROW_RADIUS, theme.ROW_RADIUS)
            lh = theme.line_height("row_name")
            top = r.top() + (r.height() - lh) / 2
            x = r.left() + theme.ROW_PAD[3]
            ended = f"ended {clock(e.ended_at)}"
            room = self.row_space[i] - theme.ROW_INNER_GAP - paint.text_width(theme.font("label"), ended)
            name_w = paint.text(p, theme.font("row_name"), ink, x, top, lh, e.name, width=room)
            paint.text(p, theme.font("label"), ink, x + name_w + theme.ROW_INNER_GAP,
                       r.top() + (r.height() - theme.line_height("label")) / 2, theme.line_height("label"), ended)
        p.end()
