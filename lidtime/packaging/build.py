"""Build dist/Lidtime/Lidtime.exe: python packaging/build.py"""
import struct
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from lidtime import theme  # noqa: E402
from lidtime.ui.tray import app_icon  # noqa: E402


def write_ico(path: Path) -> None:
    """Multi-size .ico with PNG entries."""
    icon, images = app_icon(), []
    for size in theme.ICON_SIZES:
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        icon.pixmap(size, size).save(buf, "PNG")
        images.append((size, bytes(buf.data())))
    out = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    for size, data in images:
        s = 0 if size >= 256 else size
        out += struct.pack("<BBBBHHII", s, s, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    path.write_bytes(out + b"".join(d for _, d in images))


if __name__ == "__main__":
    app = QApplication([])
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    ico = build / "lidtime.ico"
    write_ico(ico)
    sep = ";"
    subprocess.run([
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed",
        "--name", theme.APP_NAME, "--icon", str(ico),
        "--paths", str(ROOT / "src"),
        "--add-data", f"{ROOT / 'assets'}{sep}assets",
        "--distpath", str(ROOT / "dist"), "--workpath", str(build / "pyinstaller"),
        "--specpath", str(build),
        "--exclude-module", "PySide6.QtNetwork", "--exclude-module", "PySide6.QtQml",
        "--exclude-module", "PySide6.QtQuick", "--exclude-module", "PySide6.QtWebEngineCore",
        "--exclude-module", "tkinter",
        str(ROOT / "packaging" / "run.py"),
    ], check=True)
    print("built", ROOT / "dist" / theme.APP_NAME / f"{theme.APP_NAME}.exe")
