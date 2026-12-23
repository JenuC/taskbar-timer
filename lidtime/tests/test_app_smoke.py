"""Runs the real App against a temp state file: start, toggle, end a countdown, restart."""
import time

import pytest

pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication

from lidtime import store, theme, timers as T, winapi
from lidtime.app import App


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    theme.load_fonts()
    return app


@pytest.fixture
def make_app(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr(winapi, "read_log", lambda *a, **k: [])
    monkeypatch.setattr(winapi, "flash", lambda hwnd: None)
    apps = []

    def make():
        a = App(qapp, tmp_path / "state.json")
        a.start()
        apps.append(a)
        return a
    yield make
    for a in apps:
        a.tick_timer.stop()
        a.sink.unregister()
        a.alert.hide()
        a.win.hide()
        if a.tray:
            a.tray.hide()


def test_start_toggle_and_restore(make_app, tmp_path):
    a = make_app()
    assert a.win.isVisible()
    a.toggle(0)
    assert a.timers[0].state == "running"
    a.save()
    b = make_app()
    assert b.timers[0].state == "running"
    assert b.timers[0].started_at == a.timers[0].started_at


def test_countdown_end_opens_one_alert_for_two(make_app):
    a = make_app()
    now = time.time()
    for i in (1, 3):
        T.run_for(a.timers[i], now - 100, 10)
    a.check_ends(now)
    assert a.alert.isVisible() and len(a.alert.entries) == 2
    assert a.alert.title() == "2 timers are done"
    assert a.timers[1].ended_at == now - 90
    a.alert.add5.emit(1)
    assert a.timers[1].state == "running" and len(a.alert.entries) == 1
    a.alert.dismiss.emit(3)
    assert not a.alert.isVisible()


def test_end_while_locked_alerts_at_unlock(make_app):
    a = make_app()
    now = time.time()
    a.on_event("lock", now)
    T.run_for(a.timers[1], now - 100, 10)
    a.check_ends(now)
    assert not a.alert.isVisible()
    a.on_event("unlock", now + 5)
    assert a.alert.isVisible() and a.alert.entries[0].ended_at == now - 90


def test_lock_pauses_only_flagged(make_app):
    a = make_app()
    a.toggle(0)  # Writing: pause on lock
    a.toggle(1)  # Incubation: keeps going
    a.on_event("lock", time.time())
    assert a.timers[0].state == "paused" and a.timers[1].state == "running"
    a.on_event("unlock", time.time())
    assert a.timers[0].state == "running"


def test_on_top_change_keeps_event_window(make_app):
    a = make_app()
    hwnd = a.sink.hwnd
    a.set_ui("on_top", False)
    a.set_ui("on_top", True)
    assert int(a.sink.winId()) == hwnd


def test_bad_state_file_recovers(qapp, tmp_path, make_app):
    (tmp_path / "state.json").write_text("garbage")
    a = make_app()
    assert [t.name for t in a.timers][0] == "Writing"
    assert (tmp_path / "state.bad.json").exists()


def test_parse_log():
    xml = ("<Event><System><Provider Name='Microsoft-Windows-Winlogon'/><EventID>7001</EventID>"
           "<TimeCreated SystemTime='2026-12-12T00:48:26.9890000Z'/></System></Event>"
           "<Event><System><Provider Name='Microsoft-Windows-Kernel-Power' Guid='{x}'/>"
           "<EventID>507</EventID><TimeCreated SystemTime='2026-12-22T11:33:37.1350000Z'/></System></Event>")
    ev = winapi.parse_log(xml)
    assert [k for k, _ in ev] == ["logon", "wake"]
    assert ev[1][1] == pytest.approx(1797939217.135, abs=1)


def test_history_records_events(make_app, tmp_path):
    a = make_app()
    a.on_event("lid_close", 1_000_000.0)
    a.set_ui("history", False)
    a.on_event("lock", 1_000_001.0)
    events = [r["event"] for r in a.history.rows()]
    assert events == ["app_start", "lid_close"]


def test_hotkey_toggles_its_timer(make_app):
    a = make_app()
    assert len(a.hotkeys) == 4 and all(a.hotkeys)
    a.sink.hotkey.emit(2)
    assert [t.state for t in a.timers][2] == "running"
    a.sink.hotkey.emit(2)
    assert a.timers[2].state == "paused"
