"""Tray icon and menu."""
from __future__ import annotations

import os

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QAction, QActionGroup, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from .. import theme, winapi


def app_icon() -> QIcon:
    """A dark rounded square holding the four timer colors."""
    icon = QIcon()
    for size in theme.ICON_SIZES:
        pm = QPixmap(size, size)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(theme.CARD))
        p.drawRoundedRect(QRectF(0, 0, size, size), size * theme.ICON_RADIUS, size * theme.ICON_RADIUS)
        pad, gap = size * theme.ICON_PAD, size * theme.ICON_GAP
        cell = (size - 2 * pad - gap) / 2
        for i, name in enumerate(theme.COLOR_ORDER):
            row, col = divmod(i, 2)
            p.setBrush(theme.base(name))
            r = QRectF(pad + col * (cell + gap), pad + row * (cell + gap), cell, cell)
            p.drawRoundedRect(r, cell * theme.ICON_CELL_RADIUS, cell * theme.ICON_CELL_RADIUS)
        p.end()
        icon.addPixmap(pm)
    return icon


class Tray(QSystemTrayIcon):
    def __init__(self, app):
        super().__init__(app_icon(), app)
        self.app = app
        self.setToolTip(theme.APP_NAME)
        m = self.menu = QMenu()
        self.show_action = m.addAction("Hide", self.toggle_window)
        m.addSeparator()
        self.compact = self._check(m, "Compact", lambda on: app.set_ui("compact", on))
        self.on_top = self._check(m, "Always on top", lambda on: app.set_ui("on_top", on))
        op = m.addMenu("Opacity")
        group = QActionGroup(op)
        self.opacity: dict[float, QAction] = {}
        for v in theme.OPACITY_STEPS:
            a = op.addAction(f"{round(v * 100)}%")
            a.setCheckable(True)
            a.triggered.connect(lambda _=False, v=v: app.set_ui("opacity", v))
            group.addAction(a)
            self.opacity[v] = a
        self.sound = self._check(m, "Sound", lambda on: app.set_ui("sound", on))
        self.autostart = self._check(m, "Start with Windows", self._set_autostart)
        m.addSeparator()
        self.history = self._check(m, "Keep history", lambda on: app.set_ui("history", on))
        m.addAction("Open history", self.open_history)
        m.addSeparator()
        self.keys = m.addMenu("Shortcuts")
        self.keys.aboutToShow.connect(self._fill_keys)
        m.addSeparator()
        m.addAction("Quit", app.qapp.quit)
        m.aboutToShow.connect(self.sync)
        self.setContextMenu(m)
        self.activated.connect(self._activated)
        app.win.hidden_to_tray.connect(self.sync)
        self.app.qapp.setWindowIcon(self.icon())
        self.sync()
        self.show()

    @staticmethod
    def _check(menu: QMenu, text: str, slot) -> QAction:
        a = menu.addAction(text)
        a.setCheckable(True)
        a.toggled.connect(slot)
        return a

    def sync(self):
        ui = self.app.ui
        for action, value in ((self.compact, ui["compact"]), (self.on_top, ui["on_top"]),
                              (self.sound, ui["sound"]), (self.history, ui["history"]),
                              (self.autostart, winapi.get_autostart(theme.APP_NAME))):
            action.blockSignals(True)
            action.setChecked(value)
            action.blockSignals(False)
        for v, a in self.opacity.items():
            a.setChecked(abs(v - ui["opacity"]) < 1e-3)
        self.show_action.setText("Hide" if self.app.win.isVisible() else "Show")

    def _set_autostart(self, on: bool):
        winapi.set_autostart(theme.APP_NAME, on)

    def _fill_keys(self):
        """One line per timer: its shortcut and current name, for reference."""
        self.keys.clear()
        for t, key in zip(self.app.timers, self.app.hotkeys):
            a = self.keys.addAction(f"{key or 'taken by another app'}\tStart/stop {t.name}")
            a.setEnabled(False)

    def open_history(self):
        os.startfile(self.app.history.ensure())

    def toggle_window(self):
        w = self.app.win
        if w.isVisible():
            w.hide()
        else:
            w.show()
            w.raise_()
            w.keep_on_screen()
        self.sync()

    def _activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.toggle_window()
