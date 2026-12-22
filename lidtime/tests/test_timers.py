from lidtime import timers as T
from lidtime.timers import Timer


def down(length=1500, pol=False):
    return Timer("Incubation", "amber", "down", length, pol)


def up(pol=True):
    return Timer("Writing", "green", "up", 1500, pol)


def test_states_cycle():
    t = up()
    assert t.state == "idle"
    T.toggle(t, 100)
    assert t.state == "running"
    T.toggle(t, 160)
    assert t.state == "paused" and t.elapsed(999) == 60
    T.toggle(t, 200)
    assert t.elapsed(230) == 90
    T.reset(t)
    assert t.state == "idle" and t.elapsed(500) == 0


def test_countdown_rounding():
    t = down()
    T.start(t, 0)
    assert t.shown_s(0) == 1500
    assert t.shown_s(0.2) == 1500
    assert t.shown_s(1.0) == 1499
    assert t.shown_s(1499.5) == 1  # never shows 00:00 while running


def test_countup_rounds_down():
    t = up()
    T.start(t, 0)
    assert t.shown_s(59.99) == 59


def test_end_uses_calculated_moment():
    t = down(length=60)
    T.start(t, 1000)
    assert not T.check_end(t, 1059)
    assert T.check_end(t, 1075)  # tick noticed late
    assert t.ended_at == 1060 and t.state == "ended"
    assert not T.check_end(t, 1080)


def test_end_after_pause():
    t = down(length=60)
    T.start(t, 0)
    T.pause(t, 20)
    T.start(t, 100)
    T.check_end(t, 500)
    assert t.ended_at == 140


def test_toggle_on_ended_dismisses():
    t = down(length=10)
    T.start(t, 0)
    T.check_end(t, 10)
    T.toggle(t, 20)
    assert t.state == "idle" and t.shown_s(20) == 10


def test_add_five_and_restart_keep_saved_length():
    t = down(length=1500)
    T.start(t, 0)
    T.check_end(t, 1500)
    T.run_for(t, 2000, T.SNOOZE_S)
    assert t.state == "running" and t.shown_s(2000) == 300 and t.length_s == 1500
    T.check_end(t, 2300)
    assert t.ended_at == 2300
    T.run_for(t, 3000, None)
    assert t.shown_s(3000) == 1500


def test_lock_pauses_only_flagged_and_unlock_resumes_only_those():
    a, b, c = up(pol=True), down(pol=False), up(pol=True)
    T.start(a, 0)
    T.start(b, 0)
    for t in (a, b, c):
        T.on_lock(t, 100)
    assert a.state == "paused" and a.auto_paused
    assert b.state == "running"
    assert c.state == "idle"
    for t in (a, b, c):
        T.on_unlock(t, 400)
    assert a.state == "running" and a.elapsed(400) == 100
    assert c.state == "idle"
    assert b.elapsed(400) == 400


def test_auto_paused_with_zero_elapsed_is_not_idle():
    a = up()
    T.start(a, 50)
    T.on_lock(a, 50)
    assert a.state == "paused"


def test_manual_pause_not_resumed_by_unlock():
    a = up()
    T.start(a, 0)
    T.pause(a, 10)
    T.on_lock(a, 20)
    T.on_unlock(a, 30)
    assert a.state == "paused"


def test_skip_gap():
    a, b = up(pol=True), down(pol=False)
    T.start(a, 0)
    T.start(b, 0)
    for t in (a, b):
        T.skip_gap(t, 100, 1000)
    assert a.elapsed(1010) == 110
    assert b.elapsed(1010) == 1010


def test_settings_reset_rules():
    t = down()
    T.start(t, 0)
    T.change_settings(t, name="Soak", color="blue", mode="down", length_s=1500, pause_on_lock=False)
    assert t.state == "running" and t.name == "Soak"
    T.change_settings(t, name="Soak", color="blue", mode="down", length_s=600, pause_on_lock=False)
    assert t.state == "idle" and t.shown_s(5) == 600


def test_formats():
    assert T.fmt_hms(0) == "00:00"
    assert T.fmt_hms(36 * 60 + 15) == "36:15"
    assert T.fmt_hms(3600 + 12 * 60 + 8) == "1:12:08"
    assert T.fmt_hms(10**7) == "99:59:59"
    assert T.fmt_duration(4 * 60 + 30) == "4m"
    assert T.fmt_duration(3600 + 14 * 60) == "1h 14m"
    assert T.fmt_duration(10 * 3600 + 6 * 60) == "10h 06m"
