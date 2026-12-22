"""Fake data for --demo, matching the mockup's scenes."""
from __future__ import annotations

import datetime as dt
import time

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from . import theme
from .timers import Timer, default_timers, fmt_duration, fmt_hms
from .ui.alert import AlertWindow, Entry
from .ui.paint import clock
from .ui.pulse import Pulse
from .ui.window import MainWindow

SCENES = ["normal", "ended", "compact", "settings", "alert", "alert-multi", "hover", "compact-long"]


def today(h: int, m: int) -> float:
    return dt.datetime.combine(dt.date.today(), dt.time(h, m)).timestamp()


def run_up(t: Timer, now: float, s: float) -> Timer:
    t.started_at = now - s
    return t


def scene_timers(scene: str, now: float) -> list[Timer]:
    w, inc, ana, brk = default_timers()
    if scene in ("normal", "compact", "settings"):
        run_up(w, now, 4328)
        run_up(inc, now, 25 * 60 - 18 * 60 - 42 + 0.5)
        ana.banked_s = 2175
        return [w, inc, ana, brk]
    if scene == "ended":
        run_up(w, now, 4730)
        inc.ended_at, inc.banked_s = today(14, 34), inc.target
        ana.banked_s = 2175
        return [w, inc, ana, brk]
    if scene == "hover":
        brk.name, brk.mode = "A thirty character timer name", "up"
        run_up(w, now, 4328)
        ana.banked_s = 2175
        run_up(brk, now, 99 * 3600 + 59 * 60 + 59)
        inc.name, inc.mode, inc.color = "Reading", "up", "amber"
        ana.color, brk.color = "blue", "coral"
        return [w, ana, brk, inc]
    if scene == "compact-long":
        run_up(w, now, 10 * 3600 + 4 * 60 + 51)
        inc.ended_at, inc.banked_s = today(14, 34), inc.target
        ana.banked_s = 2175
        return [w, inc, ana, brk]
    return [w, inc, ana, brk]


def run(scene: str, shot: str | None) -> int:
    app = QApplication.instance()
    now = time.time()
    timers = scene_timers(scene, now)
    back = {"ended": 81 * 60, "compact-long": 10 * 3600 + 6 * 60}.get(scene, 74 * 60)
    back_on = now - back
    pulse = Pulse(animate=True)
    win = MainWindow(on_top=False)
    alert = AlertWindow(pulse)

    def tick():
        t = time.time()
        win.card.set_header(clock(today(8, 42)), fmt_duration(t - back_on), f"Most recent opening: {clock(today(8, 42))}")
        win.strip.set_header(fmt_duration(t - back_on), t - back_on >= 10 * 3600)
        win.card.refresh(timers, t, pulse.value())
        win.strip.refresh(timers, t, pulse.value())

    pulse.frame.connect(tick)
    if scene in ("ended", "compact-long", "alert", "alert-multi"):
        pulse.start()
    page = {"compact": "strip", "compact-long": "strip", "settings": "editor"}.get(scene, "card")
    if page == "editor":
        win.editor.load(1, timers[1])
    win.show_page(page)
    if scene == "hover":
        win.card.tiles[0]._hover = True
        win.card.tiles[1].setProperty("demoFocus", True)
    tick()
    clock_timer = QTimer(interval=1000, timeout=tick)
    clock_timer.start()

    target = win
    if scene.startswith("alert"):
        entries = [Entry(1, "Incubation", "amber", 25 * 60, today(14, 34))]
        if scene == "alert-multi":
            entries.append(Entry(3, "Break", "coral", 15 * 60, today(14, 36)))
        alert.set_entries(entries)
        alert.present()
        alert.dismiss.connect(lambda i: app.quit())
        alert.dismiss_all.connect(app.quit)
        target = alert
    else:
        win.move(200, 200)
        win.show()
    win.editor.cancelled.connect(app.quit)

    if shot:
        def save():
            target.grab().save(shot)
            app.quit()
        QTimer.singleShot(theme.SHOT_DELAY_MS, save)
    return app.exec()
