"""History CSV: rows, System log backfill without duplicates, retry while the file is locked."""
import csv

from lidtime.history import HEADER, History


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.reader(f))


def test_add_writes_header_once(tmp_path):
    h = History(tmp_path / "history.csv")
    h.add("lid_open", 1_000_000.0)
    h.add("unlock", 1_000_010.5)
    rows = read(h.path)
    assert rows[0] == HEADER
    assert [r[1] for r in rows[1:]] == ["lid_open", "unlock"]
    assert rows[2][2] == "live" and float(rows[2][3]) == 1_000_010.5


def test_backfill_skips_recorded_events(tmp_path):
    h = History(tmp_path / "history.csv")
    h.add("wake", 1_000_000.0)                       # seen live
    log = [("wake", 1_000_001.2), ("wake", 2_000_000.0), ("logon", 1_000_000.0)]
    assert h.backfill(log) == 2                      # the live wake is not repeated
    assert h.backfill(log) == 0                      # nor is anything on a second start
    assert [(r["event"], r["source"]) for r in h.rows()] == [
        ("wake", "live"), ("logon", "log"), ("wake", "log")]


def test_locked_file_keeps_rows_until_next_flush(tmp_path):
    path = tmp_path / "history.csv"
    path.mkdir()                                     # stands in for a file Excel has locked
    h = History(path)
    h.add("lock", 1_000_000.0)
    assert h.pending and h.backfill([("lock", 1_000_030.0)]) == 0
    path.rmdir()
    assert h.flush() and not h.pending
    assert [r["event"] for r in h.rows()] == ["lock"]
