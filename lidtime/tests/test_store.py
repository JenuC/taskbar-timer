import json

from lidtime import store, timers as T
from lidtime.session import Session


def test_missing_file(tmp_path):
    assert store.load(tmp_path / "state.json") is None


def test_roundtrip_restores_running_timers(tmp_path):
    p = tmp_path / "state.json"
    ts = T.default_timers()
    T.start(ts[0], 100)
    T.start(ts[1], 100)
    T.pause(ts[1], 160)
    store.save(p, store.build(ts, Session(back_on=5.0), 200, {"compact": True}))
    data = store.load(p)
    again = store.timers_from(data)
    assert again == ts
    assert again[0].elapsed(400) == 300
    assert Session.from_dict(data["session"]).back_on == 5.0
    assert data["ui"] == {"compact": True}
    assert not (tmp_path / "state.tmp").exists()


def test_bad_file_set_aside(tmp_path):
    p = tmp_path / "state.json"
    p.write_text("{not json")
    assert store.load(p) is None
    assert (tmp_path / "state.bad.json").exists() and not p.exists()


def test_wrong_shape_set_aside(tmp_path):
    p = tmp_path / "state.json"
    p.write_text(json.dumps({"timers": [{"name": "x"}]}))
    assert store.load(p) is None
    assert (tmp_path / "state.bad.json").exists()


def test_defaults_when_no_timers():
    ts = store.timers_from(None)
    assert [t.name for t in ts] == ["Writing", "Incubation", "Analysis", "Break"]
    assert [t.pause_on_lock for t in ts] == [True, False, True, False]
