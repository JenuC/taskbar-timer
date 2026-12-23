# Lidtime build: what Claude did

Built on 2026-12-22 from `HANDOFF.md` and `mockup.png`. The app is in `lidtime/`; run and build commands are in `lidtime/README.md`.

## Agents

| Agent | Model | Worked on |
|---|---|---|
| Main agent (the Claude Code session itself) | Claude Opus 5.5 (`claude-opus-5-5`) | Everything: milestones 0 to 4 and this summary |

No subagents or teams were used, so no other agent touched the code.

## Commits

| Commit | Milestone | Agent |
|---|---|---|
| `962ae07` | 0: handoff, mockup, fonts and event probe | Main agent (Claude Opus 5.5) |
| `434f6c1` | 1: timer, session and storage logic with tests | Main agent (Claude Opus 5.5) |
| `256e3ce` | 2: theme and all UI views with demo scenes | Main agent (Claude Opus 5.5) |
| `11b1fdd` | 3: tick, clicks, alerts, Windows events and saved state | Main agent (Claude Opus 5.5) |
| `b9d2323` | 4: tray menu, start with Windows, packaged exe | Main agent (Claude Opus 5.5) |
| `d6d9174` | This summary | Main agent (Claude Opus 5.5) |
| `23f1007` | History CSV of lid, power and sign-in events | Main agent (Claude Opus 5.5) |
| (this commit) | Ctrl+Alt+1–4 shortcuts for the timers | Main agent (Claude Opus 5.5) |

Each commit message ends with a `Model:` line naming the model and agent that did the work.

## Steps

### Milestone 0: check the laptop

Agent: main agent (Claude Opus 5.5)

1. Read `HANDOFF.md` and `mockup.png`, and pulled the exact CSS values from `mockup.html`.
2. Ran `powercfg /a`. The laptop uses Modern Standby (S0 low-power idle) and has hibernate; S3 sleep is not available.
3. Queried the System log for the four events in section 6:
   - Kernel-Power 507 (left Modern Standby) appears several times a day and is the main wake signal.
   - Power-Troubleshooter 1 (resumed from sleep) is rare, probably hibernate.
   - Winlogon 7001 (signed in) and Kernel-General 12 (Windows started) only appear after a full restart; the latest was Dec 12.
4. Wrote `lidtime/tools/probe_events.py`, which registers a hidden window for lid and lock/unlock messages and prints them. All three registrations worked, and the first lid message arrived as the current state, as the handoff expects.
5. **Skipped at the user's request:** the physical lock, unlock, lid and idle test. The probe is ready for it.
6. Created the virtual environment (Python 3.14, PySide6 6.12.1, pytest, PyInstaller) and downloaded Barlow Medium, Barlow SemiBold and the OFL license from `google/fonts`.
7. Started git (on `main`) at the user's request, with one commit per milestone.

### Milestone 1: logic

Agent: main agent (Claude Opus 5.5)

1. `timers.py`: the timer model stores timestamps, never a running count. It covers start, pause, reset, dismiss, Add 5 min and Restart. A countdown's end is recorded at its calculated moment, not when the tick notices it. Also covers lock/unlock auto-pause, skipping sleep gaps, the rounding rules (count-up rounds down, countdown rounds up) and the time formats.
2. `session.py`: the "opened" and "back on" rules. A wake is only a candidate until an unlock or input within 5 minutes confirms it, and the day starts at 4:00 AM. `apply_log` fills in what happened while the app was closed.
3. **Change from the handoff:** because Modern Standby wakes are logged but unlocks are not, a wake newer than the last logged sign-in makes the app's own start count as the unlock. Without this, "back on" would date from the last full restart.
4. `store.py`: JSON state with atomic writes (temp file, then `os.replace`). An unreadable file is renamed to `state.bad.json`.
5. 31 tests, all passing.

### Milestone 2: look

Agent: main agent (Claude Opus 5.5)

1. `theme.py` holds every color, size, font and duration. Fonts load from the bundled files with tabular figures turned on, so digits don't jitter.
2. Views drawn by hand with QPainter:
   - `ui/tile.py`: the tile and its four states
   - `ui/card.py`: the header and the 2x2 grid
   - `ui/strip.py`: the compact strip
   - `ui/editor.py`: the settings panel
   - `ui/alert.py`: the single and multi-timer alert
   - `ui/window.py`: the frameless window and its cached shadow
   - `ui/pulse.py`: the shared 2 s pulse that stops after 60 s
   - `ui/paint.py`: shared helpers for text, icons, shadows and color mixing
3. Added `--demo` scenes (normal, ended, compact, settings, alert, alert-multi, plus hover and compact-long) and `--shot` to save a screenshot.
4. Wrote `tools/compare.py`, which puts each 2x screenshot beside the matching part of `mockup.png`. Compared every scene and fixed the differences: the settings label column was 8 px too narrow, and the unit labels and lock text had the wrong spacing and size. Moved the last stray sizes into `theme.py`.

### Milestone 3: connect

Agent: main agent (Claude Opus 5.5)

1. `winapi.py`:
   - a hidden event window for lid and lock/unlock messages, separate from the visible window so changing its flags can't drop the registrations
   - the taskbar flash (`FlashWindowEx`)
   - the Windows animation setting, last-input time and notification sound
   - the System log reader
   - the Start with Windows registry entry
2. `app.py`:
   - one tick, scheduled for the next whole second or the next countdown end
   - sleep gaps detected through `last_seen`
   - alerts that never take focus, wait for unlock, and turn into a list instead of stacking
   - settings save and cancel
   - window position memory
   - saves every 30 s and after every change
3. Smoke tests run the real app against a temp state file: restoring after a restart, two countdowns ending into one window, an end while locked showing after unlock, lock pausing only the flagged timers, the event window surviving an "Always on top" change, and recovery from a bad state file. 38 tests now, all passing.
4. Measured idle CPU at 0.7% of one core with two timers running.

### Milestone 4: package

Agent: main agent (Claude Opus 5.5)

1. `ui/tray.py`: a tray icon drawn from the four timer colors, with Show/Hide, Compact, Always on top, Opacity (100, 92, 84%), Sound, Start with Windows and Quit.
2. Start with Windows is on by default in the packaged app. From source it stays off until ticked, and then launches `pythonw -m lidtime`.
3. `packaging/build.py` writes a multi-size `.ico` and runs PyInstaller. The output is `lidtime/dist/Lidtime/Lidtime.exe`, a 114 MB folder.
4. Ran the packaged exe in demo mode; it draws correctly with the bundled fonts. Did not run the full packaged app, because its first run writes the Start with Windows registry entry.
5. Added `lidtime/README.md`.

### After milestone 4: history

Agent: main agent (Claude Opus 5.5)

1. `history.py`: an append-only CSV at `%LOCALAPPDATA%\Lidtime\history.csv` with `local_time`, `event`, `source` and `epoch`. Rows are held in memory while the file is locked, for example while it's open in Excel.
2. `winapi.py` now also reports lid close, sleep and sign-out live. The log reader also returns sleep (Kernel-Power 506, 42) and shutdown (EventLog 6006).
3. On startup, the app backfills System log events from while it was closed, skipping any within 2 minutes of an event already recorded. It also writes `app_start`, and writes `app_quit` on quit.
4. Tray: **Keep history** (on by default) and **Open history**.
5. Tests: three history tests and one smoke test. 42 pass. A backfill against the real log recorded 200 entries from Dec 3 to Dec 23.

### After milestone 4: shortcuts

Agent: main agent (Claude Opus 5.5)

1. `winapi.py`: the hidden event window registers system-wide shortcuts (`RegisterHotKey`): Ctrl+Alt+1–4, falling back to Ctrl+Alt+Shift+number for any key another app holds. Each one toggles its timer, the same as a click.
2. Tray: a **Shortcuts** submenu lists each timer's key and name.
3. Checked that all eight combinations were free on this laptop (US layout, so Ctrl+Alt+number types no characters). Avoided plain Alt+number, which many apps use.
4. A new smoke test, plus a real Ctrl+Alt+3 keypress sent through Windows, which started the third timer. 43 tests pass.

## Still to check by hand

Owner: the user, at the laptop.

- The live lock, unlock, lid and idle test from milestone 0 (`lidtime/tools/probe_events.py`).
- With Notepad focused and typing in progress, an alert opens and the typing continues in Notepad.
- The alert's taskbar button flashes.
- A 25-minute countdown ends within 1 second of the wall clock after real sleep.
- Sharp at 150% and 200% display scaling.
- A first run of the packaged app, which turns on Start with Windows.
- Closing and opening the lid, locking and unlocking: each adds a `live` row to history.csv.
