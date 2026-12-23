# Lidtime

Desktop widget for Windows 11: when the laptop was opened, how long you've been back on, and four timers. Spec: `../HANDOFF.md`.

```
python -m venv .venv
.venv\Scripts\pip install -e .[dev]
.venv\Scripts\python -m lidtime                 # run from source
.venv\Scripts\python -m lidtime --demo normal   # normal|ended|compact|settings|alert|alert-multi|hover|compact-long
.venv\Scripts\python -m lidtime --demo alert --shot out.png
.venv\Scripts\python -m pytest
.venv\Scripts\python packaging\build.py         # dist\Lidtime\Lidtime.exe
```

Compare 2x shots with the mockup: render with `QT_SCALE_FACTOR=2` into `..\shots\`, then `python tools\compare.py ..\shots`.

`tools\probe_events.py LOG` prints live lid, lock and unlock events (milestone 0 check).

State lives in `%LOCALAPPDATA%\Lidtime\state.json`. The packaged app turns on Start with Windows on its first run; from source it stays off until you tick it in the tray menu.

## Shortcuts

**Ctrl+Alt+1** to **Ctrl+Alt+4** start and stop the four timers, left to right, from any app, even while the widget is hidden. On an ended countdown, the key dismisses it, the same as a click. If another app already holds one of these, that timer falls back to Ctrl+Alt+Shift+number. The tray menu's **Shortcuts** submenu shows what each timer got.

## History

With **Keep history** ticked in the tray menu (the default), every lid open/close, sleep, wake, lock, unlock, sign-in and sign-out is appended to `%LOCALAPPDATA%\Lidtime\history.csv`, along with `app_start` and `app_quit`. **Open history** opens the file.

Columns: `local_time` (`2026-12-23 08:12:04`, readable by Excel), `event`, `source`, `epoch` (Unix seconds, the exact moment).

`source` is `live` for events the app saw while running. It is `log` for events read from the Windows System log at startup. That covers sleep, wake, boot, shutdown and sign-in while the app was closed: up to 200 entries back on the first run, and only new ones after that. A log entry within 2 minutes of a recorded event of the same kind counts as already recorded. Lid and lock events are only recorded live, because Windows doesn't log them. Under Modern Standby, the log also shows short background wakes (a `wake` followed by a `sleep` milliseconds later) that you never saw.

If the file is open in Excel, new rows wait in memory and are written at the next save.
