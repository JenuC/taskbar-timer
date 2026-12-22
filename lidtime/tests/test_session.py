import datetime as dt

from lidtime.session import Session


def at(day, h, m=0):
    return dt.datetime(2026, 12, day, h, m).timestamp()


def test_lid_then_unlock_opens_at_lid_time():
    s = Session()
    s.handle("lid_open", at(22, 8, 42))
    s.handle("unlock", at(22, 8, 43))
    assert s.first_opened == at(22, 8, 42)
    assert s.back_on == at(22, 8, 43)


def test_wake_without_unlock_is_discarded():
    s = Session()
    s.handle("unlock", at(22, 8, 0))
    s.handle("wake", at(22, 12, 0))
    s.handle("unlock", at(22, 12, 10))  # more than 5 min later
    assert s.first_opened == at(22, 8, 0)
    assert s.last_opened == at(22, 12, 10)


def test_wake_alone_changes_nothing():
    s = Session()
    s.handle("unlock", at(22, 8, 0))
    s.handle("wake", at(22, 13, 0))
    s.expire(at(22, 13, 6))
    assert s.first_opened == at(22, 8, 0) and s.back_on == at(22, 8, 0)
    assert not s.waiting_for_input


def test_unlock_without_candidate_counts_as_opening():
    s = Session()
    s.handle("unlock", at(22, 9, 5))
    assert s.first_opened == at(22, 9, 5)


def test_input_confirms_wake_without_sign_in():
    s = Session()
    s.handle("lid_open", at(22, 7, 0))
    s.handle("input", at(22, 7, 2))
    assert s.first_opened == at(22, 7, 0) and s.back_on == at(22, 7, 2)


def test_input_without_candidate_ignored():
    s = Session()
    s.handle("input", at(22, 7, 2))
    assert s.first_opened is None


def test_first_of_day_kept_later_openings_in_tooltip():
    s = Session()
    s.handle("unlock", at(22, 8, 0))
    s.handle("lid_open", at(22, 14, 0))
    s.handle("unlock", at(22, 14, 1))
    assert s.first_opened == at(22, 8, 0)
    assert s.last_opened == at(22, 14, 0)
    assert s.back_on == at(22, 14, 1)


def test_day_starts_at_four_and_yesterday_kept_until_next_opening():
    s = Session()
    s.handle("unlock", at(22, 8, 0))
    s.handle("unlock", at(23, 2, 0))  # still the 22nd's day
    assert s.first_opened == at(22, 8, 0)
    s.handle("wake", at(23, 5, 0))  # unconfirmed: keep yesterday
    assert s.first_opened == at(22, 8, 0)
    s.handle("unlock", at(23, 9, 0))
    assert s.first_opened == at(23, 9, 0)


def test_log_uses_last_signin_and_wake_before_it():
    s = Session()
    log = [("boot", at(22, 8, 40)), ("logon", at(22, 8, 42)), ("wake", at(21, 9, 0))]
    s.apply_log(log, now=at(22, 8, 45))
    assert s.first_opened == at(22, 8, 40) and s.back_on == at(22, 8, 42)


def test_log_does_not_override_newer_saved_values():
    s = Session(first_opened=at(22, 9, 0), last_opened=at(22, 9, 0), back_on=at(22, 9, 1))
    s.apply_log([("logon", at(22, 8, 0))], now=at(22, 10, 0))
    assert s.back_on == at(22, 9, 1)


def test_log_wake_after_signin_uses_app_start_as_unlock():
    s = Session()
    log = [("logon", at(20, 8, 0)), ("wake", at(22, 8, 40))]
    s.apply_log(log, now=at(22, 8, 41))
    assert s.first_opened == at(22, 8, 40) and s.back_on == at(22, 8, 41)


def test_log_old_wake_does_not_become_opening():
    s = Session()
    s.apply_log([("wake", at(22, 3, 0))], now=at(22, 9, 0))
    assert s.first_opened == at(22, 9, 0)


def test_roundtrip():
    s = Session(first_opened=1.0, last_opened=2.0, back_on=3.0)
    assert Session.from_dict(s.to_dict()) == s
