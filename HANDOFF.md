# Lidtime: build handoff

Lidtime is a small always-available desktop widget for Windows 11. It shows when the laptop was opened, how long the user has been back on, and four colored timers. When a countdown ends, a pulsing alert window appears.

"Lidtime" is a working name. Keep it in one constant so it can be changed.

**Files**

| File | Use |
|---|---|
| `HANDOFF.md` | This spec |
| `mockup.png` | Visual target, rendered at 2x. Look at it before writing any UI code |
| `mockup.html` | Same design with exact CSS values and the live pulse |

If this document and the mockup disagree, this document wins.

**Start here:** read this file and `mockup.png`, then do milestone 0 and report what you found before continuing.

---

## 1. Priorities

1. It looks like the mockup. Styling is a requirement here, not a finishing pass.
2. All four timers are visible at all times, in both the full card and the compact strip. No tabs, scrolling, or hidden timers.
3. The state of every timer can be read at a glance without reading text.
4. A finished countdown is hard to miss but never steals keyboard focus.
5. Timers stay correct through lock, sleep, crash, and restart.

**Out of scope for v1:** daily log or CSV export, light theme, cloud sync, more than four timers, the Windows Widgets Board.

## 2. Stack and code style

- Python 3.11+, PySide6 6.7+ (needed for `QFont.setFeature`), `ctypes` for Win32. No other runtime dependencies.
- PyInstaller for the `.exe`. pytest for tests.
- Small modules, concise code, minimal comments. No single long script.
- `timers.py` and `session.py` import neither Qt nor Win32, and take the current time as an argument so tests can control it.

```
lidtime/
  pyproject.toml
  assets/fonts/        Barlow-Medium.ttf, Barlow-SemiBold.ttf, OFL.txt
  src/lidtime/
    __main__.py        argument parsing, single-instance lock
    app.py             wires everything together, owns the tick
    theme.py           every color, size, font and duration
    timers.py          timer model and state changes
    session.py         opened / back-on logic
    winapi.py          Win32 registration, message decoding, event log
    store.py           JSON load and save
    ui/
      card.py          full card and header
      tile.py          one timer tile
      strip.py         compact strip
      editor.py        timer settings
      alert.py         end-of-timer window
      tray.py          tray icon and menu
  tests/
```

---

## 3. Styling

### 3.1 The idea

**A running timer is a solid block of its color. Everything else stays quiet.** That contrast carries the whole design, so do not add glows, gradients, blur, extra borders, or decorative icons.

All values live in `theme.py`. No hex codes, pixel sizes, or durations anywhere else.

### 3.2 Color

| Token | Hex | Use |
|---|---|---|
| `card` | `#1E2023` | Card, strip, settings, multi-timer alert |
| `tile` | `#2B2E33` | Tiles that are not running, inputs |
| `line` | `#474B52` | Toggle track when off |
| `text` | `#F4F1EA` | Main text on dark |
| `muted` | `#A8ACB2` | Labels, not-started times |
| `ink` | `#16171A` | All text and icons on a color fill |

| Timer | Base | Pulse highlight |
|---|---|---|
| 1 Green | `#6FD39E` | `#9CE4BD` |
| 2 Amber | `#F4BE4F` | `#FAD98F` |
| 3 Blue | `#8DB4FF` | `#BDD3FF` |
| 4 Coral | `#F59680` | `#F9BCAD` |

Text on a color fill is always `ink`, never white. `ink` has at least 8:1 contrast on all four base colors, and each base color has at least 6:1 on `tile`, so paused times stay readable.

The card is opaque by default. A tray menu item offers 100%, 92% and 84% opacity, applied to the card background only. Text and tiles stay fully opaque.

### 3.3 Type

Barlow, bundled with the app. Get the TTFs from `ofl/barlow` in the `google/fonts` GitHub repository and include its license file.

| Role | Size / line | Weight |
|---|---|---|
| Tile time | 32 / 32 | SemiBold |
| Alert title | 28 / 32 | SemiBold |
| Header value, multi-alert title | 22 / 28 | SemiBold |
| Alert detail | 15 / 20 | Medium |
| Tile name, buttons, strip times | 14 / 18 | SemiBold |
| Labels, small detail | 13 / 17 | Medium |

- Use `setPixelSize`, not point size.
- **Turn on tabular figures everywhere:** `font.setFeature(QFont.Tag("tnum"), 1)`. Barlow's default digits have different widths, so without this the time jitters every second.
- Qt may register the weights as separate families, such as `Barlow SemiBold`. Read the name from `QFontDatabase.applicationFontFamilies()` rather than hard-coding it.
- Sentence case. No all-caps labels.

### 3.4 Layout

Logical pixels. Qt handles display scaling.

**Full card: 348 x 281**

```
┌──────────────────────────────────────┐  radius 18, padding 14
│   Laptop opened      Back on for     │  13 muted
│   8:42 AM            1h 14m          │  22 text
│ ┌────────────────┐ ┌────────────────┐│
│ │ Writing      ⏸ │ │ Incubation   ⏸ ││  tile 156 x 92, radius 12
│ │                │ │                ││  gap 8
│ │ 1:12:08        │ │ 18:42  of 25:00││
│ │                │ │ ━━━━━━━━━───── ││
│ └────────────────┘ └────────────────┘│
│ ┌────────────────┐ ┌────────────────┐│
│ │ Analysis     ▶ │ │ Break        ▶ ││
│ │ 36:15          │ │ 15:00          ││
│ │                │ │ ━━━━━━━━━━━━━━ ││
│ └────────────────┘ └────────────────┘│
└──────────────────────────────────────┘
```

- Header text lines up with the tile text below it (12 px inside each tile's left edge).
- Inside a tile: name 12 from left and 10 from top, icon 14 x 14 at 12 from right and top, time 12 from left and 17 from bottom, so times share a baseline across a row.
- Progress bar (countdowns only): 3 high, 12 from the sides, 8 from the bottom. It shows time **remaining** and shrinks toward the left.
- Show `of 25:00` only when the remaining time and the total are both under one hour. Otherwise it does not fit, and the bar is enough.
- Long names are cut with an ellipsis 52 px from the tile's right edge, which leaves room for the hover icon so nothing moves.
- Shadow: `0 10 28`, `ink` at 32%. Draw it once into a cached pixmap; a live `QGraphicsDropShadowEffect` re-renders on every tick.

**Compact strip: 348 x 44**, radius 12. "Back on" duration on the left, then four 62 x 28 pills (radius 7, gap 6) in timer order. Pills use the same state styling as tiles, without names. A pill's tooltip gives its name. Use 12 px text for any time of ten hours or more, including the duration on the left.

### 3.5 Tile states

| State | Fill | Time | Icon | Other |
|---|---|---|---|---|
| Not started | `tile` | `muted` | Play, timer color | Bar in timer color |
| Running | timer color | `ink` | Pause, `ink` | Bar in `ink`, track `ink` at 20% |
| Paused | `tile` | timer color | Play, timer color | 1.5 px inset outline in timer color |
| Ended | pulses base to highlight | "Done" in `ink` | Check, `ink` | End time at right, no bar |

Color is never the only signal. Fill, outline, and icon each identify the state on their own.

- **Hover:** a "more" icon (three dots) appears to the left of the state icon and opens settings. Nothing moves.
- **Keyboard focus:** 2 px `text` ring, 2 px outside the tile.
- **State change:** 120 ms color fade. No other motion apart from the pulse.

Draw icons as `QPainterPath`, not font glyphs or emoji: pause is two 3 x 9 bars with 1 px corner radius, play is a triangle with round joins (2 px stroke in the fill color), check and more as in the mockup.

### 3.6 Time format

- Under an hour `MM:SS`, otherwise `H:MM:SS`. Maximum 99:59:59.
- Count-up rounds down. Countdown rounds up, so it reads 25:00 at the start and never shows 00:00 while running.
- Header duration: `4m`, then `1h 14m`. Clock times follow the Windows 12/24-hour setting.

---

## 4. Timers

Four timers, independent of each other: any number can run at once. Each counts up or counts down.

**Defaults:** Writing (up), Incubation (down, 25:00), Analysis (up), Break (down, 15:00). Names, modes, lengths, and colors are editable.

### Interaction

| Action | Result |
|---|---|
| Click tile, or Space | Start or pause. On an ended tile, dismiss |
| Right-click tile | Menu: Start/Pause, Reset, Settings |
| `R` / `E` on a focused tile | Reset / Settings |
| Drag card | Move the widget. Position is remembered and kept on-screen |
| Double-click header | Switch between card and strip |

Treat a press as a drag once it moves past `QApplication.startDragDistance()`, so dragging from a tile never toggles it.

### Model

Store timestamps, never a running count.

```python
@dataclass
class Timer:
    name: str
    color: str
    mode: Literal["up", "down"]
    length_s: int
    pause_on_lock: bool
    banked_s: float = 0
    started_at: float | None = None    # epoch seconds, None when not running
    target_s: int | None = None        # current countdown length, None = length_s
    ended_at: float | None = None
    auto_paused: bool = False
```

`elapsed = banked_s + (now - started_at if started_at else 0)`

A countdown ends at `started_at + target - banked_s`. Record that calculated moment as `ended_at`, not the time the tick noticed it.

### Lock, sleep and restart

| | Count-up default | Countdown default |
|---|---|---|
| `pause_on_lock` | On | Off |

Countdowns keep going by default because an incubation does not stop when the laptop is locked. This is a per-timer setting.

- **On lock:** pause running timers with `pause_on_lock` and set `auto_paused`. **On unlock:** resume only those.
- **Sleep, shutdown, crash:** keep a `last_seen` time, updated every tick and saved every 30 s. If a tick or startup finds a gap over 90 s, timers with `pause_on_lock` exclude the gap. Other timers include it.
- A countdown that ended while the app was closed or the laptop asleep alerts at the next unlock or startup.

### Tick

One timer for the whole app, scheduled for the next whole-second boundary. Repaint only tiles whose text or bar changed.

---

## 5. When a countdown ends

Three things happen together:

1. The tile switches to **Ended** and pulses.
2. The **alert window** opens and pulses.
3. The alert's **taskbar button flashes** until the window is brought to the front.

### Alert window

**One timer: 380 x 150**, radius 18, padding 20, filled with the timer's color.

```
Incubation is done
25:00 countdown, ended at 2:34 PM
[Dismiss]  [Add 5 min]  [Restart]
```

**Several timers:** if another countdown ends while the alert is open, the same window becomes a list on `card` background: title "2 timers are done", one colored row per timer with its own **Add 5 min** and **Restart**, and **Dismiss all**. Never stack windows.

| Button | Result |
|---|---|
| Dismiss | Timer returns to not started, at full length |
| Add 5 min | Runs a new 5-minute countdown from now. Saved length is unchanged |
| Restart | Runs the full length again from now |

- If it is shown more than a minute late, the detail line says so: "ended at 2:34 PM, 12 min ago".
- Opens in the center of the screen the widget is on, above other windows.
- **Must not take keyboard focus.** Use `WA_ShowWithoutActivating`. Someone typing when it opens must not dismiss it with Space or Enter.
- It never closes by itself.
- Sound is off by default. A tray menu item turns on a single Windows notification sound.

### Pulse

- Fill moves from base to highlight and back, 2 s for the full cycle, ease in-out. Never faster than this: rapid full-window flashing can trigger seizures.
- After 60 s the pulse stops on the base color. The window stays open.
- If the laptop is locked, start the 60 s at unlock.
- If Windows animation effects are off (`SPI_GETCLIENTAREAANIMATION`), use the solid highlight color with no pulse.

### Taskbar flash

Call `FlashWindowEx` with `FLASHW_ALL | FLASHW_TIMERNOFG`. This only works if the window has a taskbar button, so the alert must be a normal `Qt.Window` (frameless, stays on top) and **not** `Qt.Tool`. The main widget is `Qt.Tool`, so it does not sit in the taskbar.

---

## 6. Opened and back on

**Opened** is the first time the laptop was opened today. Its tooltip shows the most recent opening. **Back on for** is the time since the last unlock or sign-in. A day starts at 4:00 AM.

### Live events

Create one hidden `QWidget`, call `winId()`, and register that handle. Do not use the visible window: changing its flags can recreate the native handle and silently drop the registrations.

| Event | Register | Message |
|---|---|---|
| Lid | `RegisterPowerSettingNotification`, GUID `BA3E0F4D-B817-4094-A2D1-D56379E6A0F3` | `WM_POWERBROADCAST` 0x0218, wParam `PBT_POWERSETTINGCHANGE` 0x8013, data 1 = open |
| Lock, unlock | `WTSRegisterSessionNotification`, flag 0 | `WM_WTSSESSION_CHANGE` 0x02B1, wParam 0x7 = lock, 0x8 = unlock |

- Treat the first lid message after registering as the current state, not as an opening.
- Declare `argtypes` and `restype` for every ctypes call. Handles are 64-bit and get truncated otherwise.
- Unregister on exit.

### Rules

Implement as a plain class that receives `(event, time)`:

1. A lid-open or wake is only a candidate. Keep the most recent one.
2. If an unlock or sign-in follows within 5 minutes, the laptop was opened at the candidate's time. Otherwise discard it. This filters out Windows waking by itself.
3. An unlock with no candidate counts as an opening at the unlock time. This covers a docked laptop or one left open overnight.
4. If Windows does not ask for sign-in after waking, accept user input (`GetLastInputInfo`) within 5 minutes in place of the unlock.
5. Keep yesterday's value past 4:00 AM until the next confirmed opening.

### When the app was not running

At startup, read the **System** log with `wevtutil qe System` and an XPath filter:

| Provider (`Microsoft-Windows-` prefix) | ID | Meaning |
|---|---|---|
| `Kernel-Power` | 507 | Left Modern Standby |
| `Power-Troubleshooter` | 1 | Resumed from sleep |
| `Kernel-General` | 12 | Windows started |
| `Winlogon` | 7001 | User signed in |

Use the last sign-in as "back on" and the wake or start just before it as "opened". If saved values are newer than the last sign-in, keep them.

**Known limit:** unlocks are only recorded in the Security log, which needs auditing and admin rights. Do not ask for admin. An unlock that happens while the app is closed is simply missed, and starting at sign-in makes that rare.

---

## 7. App behavior

- **Tray menu:** Show/Hide, Compact, Always on top, Opacity, Sound, Start with Windows, Quit. Closing the widget hides it to the tray.
- **Start with Windows:** per-user `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`. On by default in the packaged app, off when run from source.
- **Single instance:** `QLockFile`. A second launch exits.
- **Storage:** `%LOCALAPPDATA%\Lidtime\state.json`. Write to a temporary file, then `os.replace`. If the file is unreadable, rename it to `state.bad.json` and start with defaults.
- **Settings panel:** as in the mockup. Name, up/down, length, presets, color, pause on lock. The Length rows are hidden for count-up. Colors can repeat. Changing the mode or length resets that timer; changing the name or color does not.

---

## 8. Milestones

Stop after each one and show the result.

**0. Check this laptop.** Run `powercfg /a`, and write a short throwaway script that prints live lid, lock, and unlock events and the last 20 matching log entries. Ask the user to lock, unlock, close, and open the laptop once. Report which events appear and adjust section 6 if any are missing.

**1. Logic.** `timers.py`, `session.py`, `store.py`, with tests.

**2. Look.** `theme.py` and all UI with fake data. Add:
- `--demo normal|ended|compact|settings|alert|alert-multi`
- `--shot out.png`, which saves the window and exits

Compare every screenshot with `mockup.png`, fix the differences, and show them to the user before going on.

**3. Connect.** Tick, clicks, alerts, live Windows events, saved state.

**4. Package.** Tray, start with Windows, `.exe`.

## 9. Done when

**Styling**
- [ ] All six demo screenshots match the mockup in size, color, spacing, and type
- [ ] Every digit has the same width, and the time does not shift while ticking
- [ ] `99:59:59` and a 30-character name both fit in a tile
- [ ] Sharp at 100%, 150% and 200% scaling
- [ ] No color, size, or duration is set outside `theme.py`

**Alerts**
- [ ] With Notepad focused and typing in progress, an alert opens and the typing continues in Notepad
- [ ] The alert's taskbar button flashes
- [ ] Two countdowns ending together produce one window with two rows
- [ ] A countdown that ends while locked is showing, with the correct end time, after unlock

**Correctness**
- [ ] A 25-minute countdown ends within 1 second of the wall clock, including after sleep
- [ ] Killing the process and restarting it brings all four timers back correctly
- [ ] Locking pauses only the timers set to pause, and unlocking resumes only those
- [ ] A wake with no unlock does not change "Opened"
- [ ] Changing "Always on top" does not stop lock and lid events
- [ ] Idle CPU use stays under 1%
