"""'Laptop opened' and 'Back on for'. No Qt, no Win32; events carry their own time."""
from __future__ import annotations

import datetime as dt
from dataclasses import asdict, dataclass
from typing import Literal

Event = Literal["lid_open", "lid_close", "sleep", "wake", "unlock", "logon", "logoff", "input", "lock"]
CONFIRM_S = 5 * 60
DAY_START_H = 4


def day_of(t: float) -> dt.date:
    """Local calendar day, where a day starts at 4:00 AM."""
    return (dt.datetime.fromtimestamp(t) - dt.timedelta(hours=DAY_START_H)).date()


@dataclass
class Session:
    first_opened: float | None = None   # first confirmed opening of the day
    last_opened: float | None = None    # most recent confirmed opening (tooltip)
    back_on: float | None = None        # last unlock or sign-in
    candidate: float | None = None      # unconfirmed lid-open or wake

    def handle(self, event: Event, t: float) -> None:
        if event in ("lid_open", "wake"):
            self.candidate = t
        elif event in ("unlock", "logon"):
            self._confirm(t, t)
        elif event == "input":
            if self.candidate is not None and t - self.candidate <= CONFIRM_S:
                self._confirm(t, t)
        elif event == "lock":
            self.candidate = None

    @property
    def waiting_for_input(self) -> bool:
        return self.candidate is not None

    def expire(self, now: float) -> None:
        if self.candidate is not None and now - self.candidate > CONFIRM_S:
            self.candidate = None

    def _confirm(self, t: float, back_on: float) -> None:
        c = self.candidate
        opened = c if c is not None and 0 <= t - c <= CONFIRM_S else t
        self.candidate = None
        self.back_on = back_on
        self._record_opening(opened)

    def _record_opening(self, t: float) -> None:
        f = self.first_opened
        if f is None or day_of(t) > day_of(f) or (day_of(t) == day_of(f) and t < f):
            self.first_opened = t
        if self.last_opened is None or t > self.last_opened:
            self.last_opened = t

    def apply_log(self, entries: list[tuple[str, float]], now: float) -> None:
        """Startup: fill in what happened while the app was closed.

        entries: ("wake" | "boot" | "logon", time), any order, from the System log.
        The last sign-in is 'back on' and the wake or start just before it is 'opened'.
        Under Modern Standby unlocks are not logged, so if a wake is newer than the
        last sign-in, the app's own start stands in for the unlock (rule 3).
        """
        logons = sorted(t for k, t in entries if k == "logon" and t <= now)
        wakes = sorted(t for k, t in entries if k in ("wake", "boot") and t <= now)
        last_logon = logons[-1] if logons else None
        last_wake = wakes[-1] if wakes else None

        if last_wake is not None and (last_logon is None or last_wake > last_logon):
            if self.back_on is not None and self.back_on >= last_wake:
                return
            self.candidate = last_wake
            self._confirm(now, now)
            return
        if last_logon is None or (self.back_on is not None and self.back_on >= last_logon):
            return
        before = [w for w in wakes if w <= last_logon]
        self.candidate = before[-1] if before else None
        self._confirm(last_logon, last_logon)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict | None) -> "Session":
        d = d or {}
        return cls(**{k: d.get(k) for k in ("first_opened", "last_opened", "back_on", "candidate")})
