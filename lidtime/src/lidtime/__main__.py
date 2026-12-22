"""Entry point: arguments, single-instance lock, then the app or a demo scene."""
from __future__ import annotations

import argparse
import sys

from PySide6.QtCore import QLockFile
from PySide6.QtWidgets import QApplication

from . import store, theme


def main(argv: list[str] | None = None) -> int:
    from .demo import SCENES

    ap = argparse.ArgumentParser(prog=theme.APP_NAME.lower())
    ap.add_argument("--demo", choices=SCENES, help="show a scene with fake data")
    ap.add_argument("--shot", metavar="PNG", help="save the window to PNG and exit (with --demo)")
    args = ap.parse_args(argv)

    app = QApplication(sys.argv[:1])
    app.setApplicationName(theme.APP_NAME)
    app.setQuitOnLastWindowClosed(False)
    theme.load_fonts()
    app.setStyleSheet(theme.stylesheet())

    if args.demo:
        from .demo import run
        return run(args.demo, args.shot)

    lock_path = store.default_path().with_name("lidtime.lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(lock_path))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        return 0
    from .app import App
    App(app).start()
    code = app.exec()
    lock.unlock()
    return code


if __name__ == "__main__":
    sys.exit(main())
