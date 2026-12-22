"""Timer settings: name, up/down, length, presets, color, pause on lock."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIntValidator, QPainter, QPen
from PySide6.QtWidgets import (QAbstractButton, QButtonGroup, QFrame, QGridLayout, QHBoxLayout,
                               QLabel, QLineEdit, QPushButton, QWidget)

from .. import theme
from ..timers import Timer
from .card import Draggable


def _font_on(w: QWidget, role: str) -> QWidget:
    w.setFont(theme.font(role))
    return w


class Field(QFrame):
    """Rounded input; optional unit after the number, e.g. '25 min'."""

    def __init__(self, unit: str = "", digits: int = 0, parent=None):
        super().__init__(parent)
        self.setObjectName("field")
        self.setFixedHeight(theme.INPUT_H)
        lay = QHBoxLayout(self)
        m = theme.QT_EDIT_MARGIN  # QLineEdit's own inset before the text
        lay.setContentsMargins(theme.INPUT_PAD - m, 0, theme.INPUT_PAD, 0)
        lay.setSpacing(theme.UNIT_GAP - m)
        self.edit = _font_on(QLineEdit(self), "input")
        self.edit.setTextMargins(0, 0, 0, 0)
        self.edit.setFrame(False)
        lay.addWidget(self.edit)
        if unit:
            self.edit.setValidator(QIntValidator(0, 10 ** digits - 1, self))
            self.edit.setMaxLength(digits)
            self.edit.textChanged.connect(self._fit)
            u = _font_on(QLabel(unit, self), "input")
            u.setObjectName("unit")
            lay.addWidget(u)
            lay.addStretch(1)
            self._fit()
        self.setFocusProxy(self.edit)

    def _fit(self):
        fm = self.edit.fontMetrics()
        self.edit.setFixedWidth(round(fm.horizontalAdvance(self.edit.text() or "0")) + 2 * theme.QT_EDIT_MARGIN + 1)

    def mousePressEvent(self, e):
        self.edit.setFocus()

    def value(self) -> int:
        return int(self.edit.text() or 0)


class Swatches(QWidget):
    changed = Signal(str)
    PAD = theme.SWATCH_PAD

    def __init__(self, parent=None):
        super().__init__(parent)
        self.color = theme.COLOR_ORDER[0]
        n = len(theme.COLOR_ORDER)
        self.setFixedHeight(theme.SWATCH + 2 * self.PAD)
        self.setMinimumWidth(n * theme.SWATCH + (n - 1) * theme.SWATCH_GAP + 2 * self.PAD)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)

    def _rect(self, i: int) -> QRectF:
        return QRectF(self.PAD + i * (theme.SWATCH + theme.SWATCH_GAP), self.PAD, theme.SWATCH, theme.SWATCH)

    def set(self, color: str):
        self.color = color
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for i, name in enumerate(theme.COLOR_ORDER):
            r = self._rect(i)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(theme.base(name))
            p.drawEllipse(r)
            if name == self.color:
                g = theme.SWATCH_RING_GAP + theme.SWATCH_RING / 2
                ring = QColor(theme.TEXT)
                p.setPen(QPen(ring, theme.SWATCH_RING))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(r.adjusted(-g, -g, g, g))
        p.end()

    def mousePressEvent(self, e):
        for i, name in enumerate(theme.COLOR_ORDER):
            if self._rect(i).adjusted(-theme.HIT_SLOP, -theme.HIT_SLOP, theme.HIT_SLOP, theme.HIT_SLOP).contains(e.position()):
                self.set(name)
                self.changed.emit(name)

    def keyPressEvent(self, e):
        step = {Qt.Key.Key_Left: -1, Qt.Key.Key_Right: 1}.get(e.key())
        if step is None:
            return super().keyPressEvent(e)
        order = theme.COLOR_ORDER
        self.set(order[(order.index(self.color) + step) % len(order)])
        self.changed.emit(self.color)


class Toggle(QAbstractButton):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setFixedSize(theme.TOGGLE_W, theme.TOGGLE_H)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.accent = theme.base("green")

    def sizeHint(self):
        return QSize(theme.TOGGLE_W, theme.TOGGLE_H)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self.accent if self.isChecked() else QColor(theme.LINE))
        h = theme.TOGGLE_H
        p.drawRoundedRect(QRectF(0, 0, theme.TOGGLE_W, h), h / 2, h / 2)
        k, inset = theme.TOGGLE_KNOB, (h - theme.TOGGLE_KNOB) / 2
        x = theme.TOGGLE_W - inset - k if self.isChecked() else inset
        p.setBrush(QColor(theme.INK) if self.isChecked() else QColor(theme.TEXT))
        p.drawEllipse(QRectF(x, inset, k, k))
        if self.hasFocus():
            p.setPen(QPen(QColor(theme.TEXT), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(QRectF(0.5, 0.5, theme.TOGGLE_W - 1, h - 1), h / 2, h / 2)
        p.end()


class EditorView(Draggable):
    saved = Signal(int, dict)
    cancelled = Signal()
    size_changed = Signal()
    RADIUS = theme.CARD_RADIUS

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("editor")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self.index = 0
        g = QGridLayout(self)
        g.setContentsMargins(*(theme.ED_PAD,) * 4)
        g.setHorizontalSpacing(theme.ED_COL_GAP)
        g.setVerticalSpacing(theme.ED_ROW_GAP)
        g.setColumnMinimumWidth(0, theme.ED_LABEL_W)
        g.setColumnStretch(1, 1)

        def label(s, row):
            l = _font_on(QLabel(s, self), "label")
            l.setFixedWidth(theme.ED_LABEL_W)
            g.addWidget(l, row, 0)
            return l

        label("Name", 0)
        self.name = Field(parent=self)
        self.name.edit.setMaxLength(theme.NAME_MAX)
        g.addWidget(self.name, 0, 1)

        label("Counts", 1)
        seg = QFrame(self)
        seg.setObjectName("seg")
        seg.setFixedHeight(theme.INPUT_H)
        sl = QHBoxLayout(seg)
        sl.setContentsMargins(*(theme.SEG_PAD,) * 4)
        sl.setSpacing(0)
        self.mode_group = QButtonGroup(self)
        self.up, self.down = QPushButton("Up", seg), QPushButton("Down", seg)
        for i, b in enumerate((self.up, self.down)):
            b.setCheckable(True)
            b.setFixedHeight(theme.INPUT_H - 2 * theme.SEG_PAD)
            self.mode_group.addButton(b, i)
            sl.addWidget(b)
        self.mode_group.idToggled.connect(self._mode_changed)
        g.addWidget(seg, 1, 1)

        self.len_label = label("Length", 2)
        self.len_row = QWidget(self)
        ll = QHBoxLayout(self.len_row)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(theme.LEN_GAP)
        self.h, self.m, self.s = Field("h", 2, self), Field("min", 2, self), Field("s", 2, self)
        for f in (self.h, self.m, self.s):
            ll.addWidget(f, 1)
            f.edit.textChanged.connect(self._sync_presets)
        g.addWidget(self.len_row, 2, 1)

        self.pre_row = QWidget(self)
        pl = QHBoxLayout(self.pre_row)
        pl.setContentsMargins(0, 0, 0, 0)
        pl.setSpacing(theme.PRESET_GAP)
        self.presets: list[QPushButton] = []
        for mins in theme.PRESETS_MIN:
            b = QPushButton(f"{mins} min", self.pre_row)
            b.setObjectName("preset")
            b.setCheckable(True)
            b.setFixedHeight(theme.PRESET_H)
            b.clicked.connect(lambda _=False, m=mins: self._preset(m))
            pl.addWidget(b, 1)
            self.presets.append(b)
        g.addWidget(self.pre_row, 3, 1)

        label("Color", 4)
        self.swatches = Swatches(self)
        self.swatches.changed.connect(self._color_changed)
        g.addWidget(self.swatches, 4, 1)

        label("Lock", 5)
        lock = QWidget(self)
        tl = QHBoxLayout(lock)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(theme.TOGGLE_GAP)
        self.toggle = Toggle(lock)
        tt = _font_on(QLabel("Pause when the laptop is locked", lock), "label")
        tt.setObjectName("toggleText")
        tt.mousePressEvent = lambda e: self.toggle.toggle()
        tl.addWidget(self.toggle)
        tl.addWidget(tt, 1)
        g.addWidget(lock, 5, 1)

        btns = QHBoxLayout()
        btns.setContentsMargins(0, theme.ED_BUTTONS_TOP, 0, 0)
        btns.setSpacing(theme.BUTTON_GAP)
        btns.addStretch(1)
        self.save_btn, cancel = QPushButton("Save", self), QPushButton("Cancel", self)
        for b, name in ((self.save_btn, "primary"), (cancel, "secondary")):
            b.setObjectName(name)
            b.setFixedHeight(theme.BUTTON_H)
            _font_on(b, "strong")
            btns.addWidget(b)
        self.save_btn.clicked.connect(self._save)
        cancel.clicked.connect(self.cancelled.emit)
        g.addLayout(btns, 6, 0, 1, 2)
        self.setFixedWidth(theme.ED_W)

    def load(self, index: int, t: Timer) -> None:
        self.index = index
        self.name.edit.setText(t.name)
        (self.down if t.mode == "down" else self.up).setChecked(True)
        h, rem = divmod(t.length_s, 3600)
        m, s = divmod(rem, 60)
        for f, v in ((self.h, h), (self.m, m), (self.s, s)):
            f.edit.setText(str(v))
        self.swatches.set(t.color)
        self.toggle.setChecked(t.pause_on_lock)
        self._color_changed(t.color)
        self._mode_changed()
        self._sync_presets()

    def length_s(self) -> int:
        return self.h.value() * 3600 + min(59, self.m.value()) * 60 + min(59, self.s.value())

    def _mode_changed(self, *_):
        down = self.down.isChecked()
        for b in (self.up, self.down):
            _font_on(b, "strong" if b.isChecked() else "input")
        for w in (self.len_label, self.len_row, self.pre_row):
            w.setVisible(down)
        self.layout().activate()
        self.setFixedHeight(self.layout().sizeHint().height())
        self.size_changed.emit()

    def _preset(self, mins: int):
        self.h.edit.setText(str(mins // 60))
        self.m.edit.setText(str(mins % 60))
        self.s.edit.setText("0")

    def _sync_presets(self, *_):
        total = self.length_s()
        for b, mins in zip(self.presets, theme.PRESETS_MIN):
            b.setChecked(total == mins * 60)
            _font_on(b, "small_button" if b.isChecked() else "label")

    def _color_changed(self, color: str):
        self.toggle.accent = theme.base(color)
        self.toggle.update()

    def _save(self):
        mode = "down" if self.down.isChecked() else "up"
        length = self.length_s()
        if mode == "down" and length <= 0:
            self.m.edit.setFocus()
            return
        self.saved.emit(self.index, {
            "name": self.name.edit.text().strip(),
            "color": self.swatches.color,
            "mode": mode,
            "length_s": length if mode == "down" else None,
            "pause_on_lock": self.toggle.isChecked(),
        })

    def in_header(self, pos) -> bool:
        return False

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._save()
        elif e.key() == Qt.Key.Key_Escape:
            self.cancelled.emit()
        else:
            super().keyPressEvent(e)
