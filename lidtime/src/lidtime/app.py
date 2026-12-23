"""Wires model, views, alerts and Windows events together; owns the tick."""
from __future__ import annotations

import sys
import time
from pathlib import Path

from PySide6.QtCore import QObject, QPoint, Qt, QTimer
from PySide6.QtGui import QGuiApplication

from . import store, theme, timers as T, winapi
from .history import History
from .session import Session
from .ui.alert import AlertWindow, Entry
from .ui.paint import clock
from .ui.pulse import Pulse
from .ui.window import MainWindow

UI_DEFAULTS = {"pos": None, "compact": False, "on_top": True, "opacity": 1.0, "sound": False,
               "autostart_set": False, "history": True}


class App(QObject):
    def __init__(self, qapp, path: Path | None = None):
        super().__init__()
        self.qapp = qapp
        self.path = path or store.default_path()
        data = store.load(self.path) or {}
        self.timers = store.timers_from(data)
        self.session = Session.from_dict(data.get("session"))
        self.last_seen: float | None = data.get("last_seen")
        self.ui = {**UI_DEFAULTS, **data.get("ui", {})}
        self.locked = False
        self.pending = False   # a countdown ended while locked
        self.last_save = 0.0
        self.history = History(self.path.with_name("history.csv"))

        self.pulse = Pulse(animate=winapi.animations_enabled(), parent=self)
        self.pulse.frame.connect(self.refresh)
        self.win = MainWindow(on_top=self.ui["on_top"])
        self.alert = AlertWindow(self.pulse)
        self.sink = winapi.EventSink()
        self.sink.event.connect(self.on_event)
        self.sink.hotkey.connect(self.toggle)
        self.hotkeys: list[str | None] = []
        self.tick_timer = QTimer(self, singleShot=True, timerType=Qt.TimerType.PreciseTimer)
        self.tick_timer.timeout.connect(self.tick)
        self.pos_timer = QTimer(self, singleShot=True, interval=500, timeout=self._remember_pos)
        self._connect_views()
        qapp.aboutToQuit.connect(self.shutdown)
        self.tray = None

    def _connect_views(self):
        for view in (self.win.card, self.win.strip):
            view.toggled.connect(self.toggle)
            view.reset.connect(self.reset)
            view.settings.connect(self.open_settings)
            view.flip.connect(self.flip)
        self.win.editor.saved.connect(self.save_settings)
        self.win.editor.cancelled.connect(self.close_settings)
        self.win.moved.connect(self.pos_timer.start)
        self.alert.dismiss.connect(lambda i: self._act(i, T.dismiss))
        self.alert.add5.connect(lambda i: self._act(i, lambda t: T.run_for(t, time.time(), T.SNOOZE_S)))
        self.alert.restart.connect(lambda i: self._act(i, lambda t: T.run_for(t, time.time(), None)))
        self.alert.dismiss_all.connect(self.dismiss_all)

    # startup and shutdown
    def start(self) -> None:
        now = time.time()
        if self.last_seen is not None and now - self.last_seen > theme.GAP_S:
            for t in self.timers:
                T.skip_gap(t, self.last_seen, now)
        for t in self.timers:
            T.on_unlock(t, now)  # we start signed in, so auto-paused timers resume
        log = winapi.read_log(count=200)
        self.session.apply_log(log, now)
        if self.ui["history"]:
            self.history.backfill(log)
            self.history.add("app_start", now)
        if self.session.back_on is None:
            self.session.handle("unlock", now)
        self.last_seen = now
        self.hotkeys = self.sink.register_hotkeys(len(self.timers))
        from .ui.tray import Tray
        self.tray = Tray(self)
        if getattr(sys, "frozen", False) and not self.ui["autostart_set"]:
            winapi.set_autostart(theme.APP_NAME, True)
            self.ui["autostart_set"] = True
        self.win.set_opacity(self.ui["opacity"])
        self.win.show_page("strip" if self.ui["compact"] else "card")
        self._place()
        self.win.show()
        self.check_ends(now)
        self.refresh()
        self.save()
        self.schedule()

    def _place(self):
        pos = self.ui.get("pos")
        if pos:
            self.win.move_content_to(QPoint(*pos))
        else:
            a = QGuiApplication.primaryScreen().availableGeometry()
            self.win.move_content_to(QPoint(a.right() - theme.CARD_W - theme.CARD_PAD, a.top() + theme.CARD_PAD))

    def shutdown(self):
        if self.ui["history"]:
            self.history.add("app_quit", time.time())
        self.save()
        self.sink.unregister()
        if self.tray:
            self.tray.hide()

    # tick
    def schedule(self):
        now = time.time()
        delay = 1.0 - (now % 1.0)
        ends = [e for t in self.timers if (e := t.end_moment()) is not None and e > now]
        if ends:
            delay = min(delay, min(ends) - now)
        self.tick_timer.start(max(1, int(delay * 1000) + 1))

    def tick(self):
        now = time.time()
        if self.last_seen is not None and now - self.last_seen > theme.GAP_S:
            for t in self.timers:
                T.skip_gap(t, self.last_seen, now)
        self.last_seen = now
        self.session.expire(now)
        if self.session.waiting_for_input and not self.locked:
            li = winapi.last_input_time()
            if self.session.candidate is not None and li > self.session.candidate:
                self.session.handle("input", li)
        self.check_ends(now)
        self.refresh()
        if now - self.last_save >= theme.SAVE_EVERY_S:
            self.save()
        self.schedule()

    def check_ends(self, now: float):
        ended = [t for t in self.timers if T.check_end(t, now)]
        self.pending |= bool(ended) and self.locked
        if ended or any(t.state == "ended" for t in self.timers):
            self.sync_alert(new=bool(ended))
        if ended:
            self.save()

    # display
    def refresh(self):
        now = time.time()
        s = self.session
        back = now - s.back_on if s.back_on is not None else None
        back_s = T.fmt_duration(back) if back is not None else ""
        tip = f"Most recent opening: {clock(s.last_opened)}" if s.last_opened else ""
        self.win.card.set_header(clock(s.first_opened), back_s, tip)
        self.win.strip.set_header(back_s, back is not None and back >= 10 * 3600)
        k = self.pulse.value()
        self.win.card.refresh(self.timers, now, k)
        self.win.strip.refresh(self.timers, now, k)
        self.alert.update()

    def sync_alert(self, new: bool = False):
        entries = [Entry(i, t.name, t.color, t.target, t.ended_at)
                   for i, t in enumerate(self.timers) if t.state == "ended"]
        if not entries:
            self.alert.set_entries([])
            self.pulse.stop()
            return
        if self.locked:
            return  # shown at unlock
        changed = [e.index for e in entries] != [e.index for e in self.alert.entries]
        if changed or new:
            self.alert.set_entries(entries)
        if new or not self.alert.isVisible():
            self.alert.present(self.win.geometry().center())
            winapi.flash(int(self.alert.winId()))
            self.pulse.start()
            if self.ui["sound"]:
                winapi.notify_sound()

    # actions
    def _act(self, i: int, fn):
        fn(self.timers[i])
        self.after_change()

    def after_change(self):
        self.sync_alert()
        self.refresh()
        self.save()
        self.schedule()

    def toggle(self, i: int):
        T.toggle(self.timers[i], time.time())
        self.after_change()

    def reset(self, i: int):
        T.reset(self.timers[i])
        self.after_change()

    def dismiss_all(self):
        for t in self.timers:
            if t.state == "ended":
                T.dismiss(t)
        self.after_change()

    def flip(self):
        self.ui["compact"] = not self.ui["compact"]
        self.win.show_page("strip" if self.ui["compact"] else "card")
        self.refresh()
        self.save()
        if self.tray:
            self.tray.sync()

    def open_settings(self, i: int):
        self.win.editor.load(i, self.timers[i])
        self.win.show_page("editor")
        self.win.show()
        self.win.activateWindow()
        self.win.editor.name.edit.setFocus()
        self.win.editor.name.edit.selectAll()

    def close_settings(self):
        self.win.show_page("strip" if self.ui["compact"] else "card")

    def save_settings(self, i: int, d: dict):
        t = self.timers[i]
        T.change_settings(t, name=d["name"] or t.name, color=d["color"], mode=d["mode"],
                          length_s=d["length_s"] or t.length_s, pause_on_lock=d["pause_on_lock"])
        self.close_settings()
        self.after_change()

    # Windows events
    def on_event(self, kind: str, t: float):
        if self.ui["history"]:
            self.history.add(kind, t)
        if kind == "lock":
            self.locked = True
            for x in self.timers:
                T.on_lock(x, t)
        elif kind == "unlock":
            self.locked = False
            for x in self.timers:
                T.on_unlock(x, t)
            self.check_ends(t)
            if self.pending:
                self.pending = False
                self.sync_alert(new=True)  # ended while locked: alert now, pulse from now
        self.session.handle(kind, t)
        self.refresh()
        self.save()
        self.schedule()

    # settings from the tray
    def set_ui(self, key: str, value):
        self.ui[key] = value
        if key == "on_top":
            self.win.set_on_top(value)
        elif key == "opacity":
            self.win.set_opacity(value)
        elif key == "compact" and value != (self.win.page is self.win.strip):
            self.ui["compact"] = not value
            self.flip()
            return
        self.save()

    def _remember_pos(self):
        p = self.win.content_pos()
        self.ui["pos"] = [p.x(), p.y()]
        self.save()

    def save(self):
        self.last_save = time.time()
        self.history.flush()
        store.save(self.path, store.build(self.timers, self.session, self.last_seen or self.last_save, self.ui))

