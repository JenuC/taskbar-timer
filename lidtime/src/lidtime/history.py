"""Append-only CSV of lid, power, sign-in and app events, for later on/off analysis. No Qt."""
from __future__ import annotations

import csv
import datetime as dt
from pathlib import Path

HEADER = ["local_time", "event", "source", "epoch"]
DEDUP_S = 120   # a System log entry this close to a recorded event of the same kind is the same event


def local_time(t: float) -> str:
    """'2026-12-23 08:12:04', a format Excel reads as a date. epoch keeps the exact moment."""
    return dt.datetime.fromtimestamp(t).strftime("%Y-%m-%d %H:%M:%S")


class History:
    def __init__(self, path: Path):
        self.path = path
        self.pending: list[list[str]] = []   # rows not yet written, e.g. while Excel locks the file

    def rows(self) -> list[dict]:
        try:
            with open(self.path, newline="", encoding="utf-8") as f:
                return list(csv.DictReader(f))
        except (FileNotFoundError, PermissionError):
            return []

    def add(self, event: str, t: float, source: str = "live") -> None:
        self.add_many([(event, t)], source)

    def add_many(self, items: list[tuple[str, float]], source: str) -> None:
        for event, t in sorted(items, key=lambda x: x[1]):
            self.pending.append([local_time(t), event, source, f"{t:.3f}"])
        self.flush()

    def flush(self) -> bool:
        if not self.pending:
            return True
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            new = not self.path.exists() or self.path.stat().st_size == 0
            with open(self.path, "a", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                if new:
                    w.writerow(HEADER)
                w.writerows(self.pending)
        except OSError:
            return False   # kept in pending; the next save tries again
        self.pending.clear()
        return True

    def ensure(self) -> Path:
        """Make sure the file exists (with its header) so it can be opened."""
        if not self.path.exists():
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "w", newline="", encoding="utf-8") as f:
                csv.writer(f).writerow(HEADER)
        self.flush()
        return self.path

    def backfill(self, entries: list[tuple[str, float]]) -> int:
        """Add System log events not yet recorded, live or from an earlier backfill. Returns how many."""
        seen: dict[str, list[float]] = {}
        for r in self.rows():
            try:
                seen.setdefault(r["event"], []).append(float(r["epoch"]))
            except (KeyError, TypeError, ValueError):
                continue
        for row in self.pending:
            seen.setdefault(row[1], []).append(float(row[3]))
        fresh = [(k, t) for k, t in entries
                 if not any(abs(t - s) <= DEDUP_S for s in seen.get(k, ()))]
        self.add_many(fresh, "log")
        return len(fresh)
