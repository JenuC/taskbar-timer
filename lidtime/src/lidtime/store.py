"""JSON state on disk: atomic writes, bad files set aside."""
from __future__ import annotations

import json
import os
from dataclasses import asdict, fields
from pathlib import Path

from .session import Session
from .timers import Timer, default_timers

APP_NAME = "Lidtime"
VERSION = 1


def default_path() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / APP_NAME / "state.json"


def load(path: Path) -> dict | None:
    """The saved dict, or None if missing. An unreadable file becomes state.bad.json."""
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("not an object")
        timers_from(data)
        return data
    except (ValueError, TypeError, KeyError, OSError):
        os.replace(path, path.with_name("state.bad.json"))
        return None


def save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
    os.replace(tmp, path)


_TIMER_FIELDS = {f.name for f in fields(Timer)}


def timers_from(data: dict | None) -> list[Timer]:
    raw = (data or {}).get("timers")
    if not raw:
        return default_timers()
    timers = [Timer(**{k: v for k, v in r.items() if k in _TIMER_FIELDS}) for r in raw]
    if len(timers) != 4 or any(t.mode not in ("up", "down") for t in timers):
        raise ValueError("expected four timers")
    return timers


def build(timers: list[Timer], session: Session, last_seen: float, ui: dict) -> dict:
    return {"version": VERSION, "timers": [asdict(t) for t in timers],
            "session": session.to_dict(), "last_seen": last_seen, "ui": ui}
