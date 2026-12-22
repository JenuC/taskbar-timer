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
