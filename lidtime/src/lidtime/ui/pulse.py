"""The shared pulse for ended tiles, pills and the alert."""
from __future__ import annotations

import time

from PySide6.QtCore import QObject, QTimer, Signal

from .. import theme
from .paint import pulse_mix


class Pulse(QObject):
    frame = Signal()

    def __init__(self, animate: bool = True, parent=None):
        super().__init__(parent)
        self.animate = animate
        self._t0: float | None = None
        self._timer = QTimer(self, interval=theme.PULSE_FRAME_MS)
        self._timer.timeout.connect(self._tick)

    def start(self) -> None:
        """Begin the 60 s pulse window (at the end, or at unlock if locked)."""
        self._t0 = time.monotonic()
        if self.animate:
            self._timer.start()
        self.frame.emit()

    def stop(self) -> None:
        self._t0 = None
        self._timer.stop()

    def value(self) -> float:
        if not self.animate:
            return 1.0 if self._t0 is not None else 0.0
        if self._t0 is None:
            return 0.0
        age = time.monotonic() - self._t0
        return 0.0 if age >= theme.PULSE_FOR_S else pulse_mix(age)

    def _tick(self):
        if self._t0 is None or time.monotonic() - self._t0 >= theme.PULSE_FOR_S:
            self._timer.stop()
        self.frame.emit()
