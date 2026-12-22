"""Put each 2x demo shot next to the matching region of mockup.png: tools/compare.py SHOTS_DIR."""
import sys
from pathlib import Path

from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter

BG = QColor("#D8D6D1")
CARD_M, ALERT_M = (56, 36), (96, 60)   # shadow margins at 2x (left, top)
# scene: (content top-left in mockup at 2x, margins)
REGIONS = {
    "normal": ((72, 128), CARD_M), "ended": ((840, 128), CARD_M),
    "compact": ((72, 806), CARD_M), "settings": ((840, 811), CARD_M),
    "hover": ((72, 1014), CARD_M), "alert": ((1608, 128), ALERT_M),
    "alert-multi": ((1608, 546), ALERT_M), "compact-long": ((1608, 1130), CARD_M),
}

app = QGuiApplication(sys.argv)
root = Path(sys.argv[1])
mock = QImage(str(Path(__file__).resolve().parents[2] / "mockup.png"))
for name, ((x, y), (ml, mt)) in REGIONS.items():
    shot = QImage(str(root / f"{name}.png"))
    if shot.isNull():
        continue
    w, h = shot.width(), shot.height()
    out = QImage(w * 2 + 20, h, QImage.Format.Format_RGB32)
    out.fill(BG)
    p = QPainter(out)
    p.drawImage(0, 0, mock.copy(x - ml, y - mt, w, h))
    p.drawImage(w + 20, 0, shot)
    p.end()
    out.save(str(root / f"cmp-{name}.png"))
    print("wrote", name, w, h)
