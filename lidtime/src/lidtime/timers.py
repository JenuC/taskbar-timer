"""Timer model. No Qt, no Win32; every function takes `now` in epoch seconds."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

Mode = Literal["up", "down"]
State = Literal["idle", "running", "paused", "ended"]
MAX_S = 99 * 3600 + 59 * 60 + 59
SNOOZE_S = 5 * 60


@dataclass
class Timer:
    name: str
    color: str
    mode: Mode
    length_s: int
    pause_on_lock: bool
    banked_s: float = 0
    started_at: float | None = None
    target_s: int | None = None
    ended_at: float | None = None
    auto_paused: bool = False

    @property
    def target(self) -> int:
        return self.length_s if self.target_s is None else self.target_s

    @property
    def state(self) -> State:
        if self.ended_at is not None:
            return "ended"
        if self.started_at is not None:
            return "running"
        return "paused" if self.banked_s > 0 or self.auto_paused else "idle"

    def elapsed(self, now: float) -> float:
        return self.banked_s + (now - self.started_at if self.started_at is not None else 0)

    def remaining(self, now: float) -> float:
        return max(0.0, self.target - self.elapsed(now))

    def shown_s(self, now: float) -> int:
        """Seconds to display: count-up rounds down, countdown rounds up."""
        if self.mode == "up":
            return min(MAX_S, int(math.floor(self.elapsed(now))))
        if self.state == "ended":
            return 0
        return min(MAX_S, int(math.ceil(self.remaining(now) - 1e-9)))

    def fraction_left(self, now: float) -> float:
        return self.remaining(now) / self.target if self.target else 0.0

    def end_moment(self) -> float | None:
        if self.mode != "down" or self.started_at is None:
            return None
        return self.started_at + self.target - self.banked_s


def default_timers() -> list[Timer]:
    return [
        Timer("Writing", "green", "up", 25 * 60, True),
        Timer("Incubation", "amber", "down", 25 * 60, False),
        Timer("Analysis", "blue", "up", 25 * 60, True),
        Timer("Break", "coral", "down", 15 * 60, False),
    ]


def start(t: Timer, now: float) -> None:
    if t.started_at is None and t.ended_at is None:
        t.started_at = now
    t.auto_paused = False


def pause(t: Timer, now: float) -> None:
    if t.started_at is not None:
        t.banked_s = t.elapsed(now)
        t.started_at = None
    t.auto_paused = False


def reset(t: Timer) -> None:
    t.banked_s = 0
    t.started_at = None
    t.target_s = None
    t.ended_at = None
    t.auto_paused = False


dismiss = reset


def toggle(t: Timer, now: float) -> None:
    """Click or Space: start, pause, or dismiss an ended timer."""
    if t.state == "ended":
        dismiss(t)
    elif t.state == "running":
        pause(t, now)
    else:
        start(t, now)


def run_for(t: Timer, now: float, seconds: int | None) -> None:
    """Restart (seconds=None: full length) or Add 5 min, counting from now."""
    reset(t)
    t.target_s = seconds
    t.started_at = now


def check_end(t: Timer, now: float) -> bool:
    """Mark a countdown ended at its calculated moment. True if it just ended."""
    end = t.end_moment()
    if end is None or now < end:
        return False
    t.ended_at = end
    t.banked_s = t.target
    t.started_at = None
    t.auto_paused = False
    return True


def on_lock(t: Timer, now: float) -> None:
    if t.state == "running" and t.pause_on_lock:
        pause(t, now)
        t.auto_paused = True


def on_unlock(t: Timer, now: float) -> None:
    if t.auto_paused:
        start(t, now)


def skip_gap(t: Timer, gap_start: float, gap_end: float) -> None:
    """Sleep or crash: timers that pause on lock leave the gap out."""
    if t.pause_on_lock and t.started_at is not None:
        t.banked_s = t.elapsed(gap_start)
        t.started_at = gap_end


def change_settings(t: Timer, *, name: str, color: str, mode: Mode, length_s: int,
                    pause_on_lock: bool) -> None:
    """Mode or length changes reset the timer; name and color do not."""
    if mode != t.mode or length_s != t.length_s:
        reset(t)
    t.name, t.color, t.mode, t.length_s, t.pause_on_lock = name, color, mode, length_s, pause_on_lock


def fmt_hms(s: int) -> str:
    s = max(0, min(MAX_S, int(s)))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h}:{m:02}:{sec:02}" if h else f"{m:02}:{sec:02}"


def fmt_duration(s: float) -> str:
    m = max(0, int(s)) // 60
    h, m = divmod(m, 60)
    return f"{h}h {m:02}m" if h else f"{m}m"
