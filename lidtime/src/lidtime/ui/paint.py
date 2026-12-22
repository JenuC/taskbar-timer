"""Drawing helpers shared by the views: text boxes, icons, shadows, color mixing."""
from __future__ import annotations

import math
from functools import lru_cache

from PySide6.QtCore import QDateTime, QLocale, QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QImage, QPainter, QPainterPath, QPen,
                           QPixmap)
from PySide6.QtWidgets import QGraphicsBlurEffect, QGraphicsPixmapItem, QGraphicsScene

from .. import theme


def mix(a: QColor, b: QColor, t: float) -> QColor:
    t = max(0.0, min(1.0, t))
    return QColor.fromRgbF(*(x + (y - x) * t for x, y in zip(a.getRgbF(), b.getRgbF())))


def pulse_mix(phase_s: float) -> float:
    """0 at base, 1 at highlight; a 2 s cosine cycle (ease in-out both ways)."""
    cycle = theme.PULSE_CYCLE_MS / 1000
    return 0.5 - 0.5 * math.cos(2 * math.pi * (phase_s % cycle) / cycle)


def baseline(fm: QFontMetricsF, top: float, line_h: float) -> float:
    """Baseline of text centred in a CSS-style line box."""
    return top + (line_h - (fm.ascent() + fm.descent())) / 2 + fm.ascent()


def text(p: QPainter, font: QFont, color: QColor, x: float, top: float, line_h: float, s: str,
         align: str = "left", width: float | None = None) -> float:
    """Draw s in a line box. x is the left edge, right edge or centre (per align). Returns width."""
    fm = QFontMetricsF(font)
    if width is not None:
        s = fm.elidedText(s, Qt.TextElideMode.ElideRight, width)
    w = fm.horizontalAdvance(s)
    if align == "right":
        x -= w
    elif align == "center":
        x -= w / 2
    p.setFont(font)
    p.setPen(color)
    p.drawText(QPointF(x, baseline(fm, top, line_h)), s)
    return w


def text_width(font: QFont, s: str) -> float:
    return QFontMetricsF(font).horizontalAdvance(s)


def rounded(rect: QRectF, r: float) -> QPainterPath:
    path = QPainterPath()
    path.addRoundedRect(rect, r, r)
    return path


def icon(p: QPainter, kind: str, x: float, y: float, color: QColor) -> None:
    """14 x 14 icons from the mockup's SVGs, drawn at (x, y)."""
    p.save()
    p.translate(x, y)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    if kind == "pause":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.drawRoundedRect(QRectF(3, 2.5, 3, 9), 1, 1)
        p.drawRoundedRect(QRectF(8, 2.5, 3, 9), 1, 1)
    elif kind == "play":
        path = QPainterPath(QPointF(4.2, 3))
        path.lineTo(4.2, 11)
        path.lineTo(10.8, 7)
        path.closeSubpath()
        p.setPen(QPen(color, 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(color)
        p.drawPath(path)
    elif kind == "check":
        path = QPainterPath(QPointF(2.8, 7.4))
        path.lineTo(5.7, 10.3)
        path.lineTo(11.3, 3.9)
        p.setPen(QPen(color, 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
    elif kind == "more":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        for cx in (2.5, 7, 11.5):
            p.drawEllipse(QPointF(cx, 7), 1.4, 1.4)
    p.restore()


def shadow_margins(spec: tuple[int, int, float]) -> tuple[int, int, int, int]:
    """left, top, right, bottom room a shadow needs around its shape."""
    dy, blur, _ = spec
    return blur, max(0, blur - dy), blur, blur + dy


@lru_cache(maxsize=16)
def shadow(w: int, h: int, radius: int, spec: tuple[int, int, float], dpr: float) -> QPixmap:
    """Blurred shape shadow, drawn once per size and cached. Covers the shape plus margins."""
    dy, blur, alpha = spec
    left, top, right, bottom = shadow_margins(spec)
    W, H = w + left + right, h + top + bottom
    src = QImage(int(W * dpr), int(H * dpr), QImage.Format.Format_ARGB32_Premultiplied)
    src.fill(Qt.GlobalColor.transparent)
    q = QPainter(src)
    q.scale(dpr, dpr)
    q.setRenderHint(QPainter.RenderHint.Antialiasing)
    q.setPen(Qt.PenStyle.NoPen)
    q.setBrush(theme.ink(alpha))
    q.drawRoundedRect(QRectF(left, top + dy, w, h), radius, radius)
    q.end()

    scene = QGraphicsScene()
    item = QGraphicsPixmapItem(QPixmap.fromImage(src))
    effect = QGraphicsBlurEffect()
    effect.setBlurRadius(blur * dpr)
    effect.setBlurHints(QGraphicsBlurEffect.BlurHint.QualityHint)
    item.setGraphicsEffect(effect)
    scene.addItem(item)
    out = QImage(src.width(), src.height(), QImage.Format.Format_ARGB32_Premultiplied)
    out.fill(Qt.GlobalColor.transparent)
    q = QPainter(out)
    scene.render(q, QRectF(0, 0, out.width(), out.height()), QRectF(0, 0, src.width(), src.height()))
    q.end()
    pm = QPixmap.fromImage(out)
    pm.setDevicePixelRatio(dpr)
    return pm


def clock(t: float | None) -> str:
    """Clock time in the Windows 12/24-hour setting."""
    if t is None:
        return ""
    return QLocale.system().toString(QDateTime.fromSecsSinceEpoch(int(t)).time(), QLocale.FormatType.ShortFormat)
