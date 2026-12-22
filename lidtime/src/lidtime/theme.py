"""Every color, size, font and duration the UI uses."""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QColor, QFont, QFontDatabase

APP_NAME = "Lidtime"

# Color
CARD = "#1E2023"
TILE = "#2B2E33"
LINE = "#474B52"
TEXT = "#F4F1EA"
MUTED = "#A8ACB2"
INK = "#16171A"

PALETTE = {  # name: (base, pulse highlight)
    "green": ("#6FD39E", "#9CE4BD"),
    "amber": ("#F4BE4F", "#FAD98F"),
    "blue": ("#8DB4FF", "#BDD3FF"),
    "coral": ("#F59680", "#F9BCAD"),
}
COLOR_ORDER = ["green", "amber", "blue", "coral"]

BAR_TRACK_IDLE = (255, 255, 255, 31)   # white at 12% on a dark tile
BAR_TRACK_RUNNING_ALPHA = 0.20         # ink on the timer color
SECONDARY_BUTTON_ALPHA = 0.12          # ink on the timer color
ROW_BUTTON_ALPHA = 0.12
OPACITY_STEPS = [1.0, 0.92, 0.84]


def base(name: str) -> QColor:
    return QColor(PALETTE.get(name, PALETTE["green"])[0])


def highlight(name: str) -> QColor:
    return QColor(PALETTE.get(name, PALETTE["green"])[1])


def ink(alpha: float = 1.0) -> QColor:
    c = QColor(INK)
    c.setAlphaF(alpha)
    return c


# Shadows: (y offset, blur, color alpha)
CARD_SHADOW = (10, 28, 0.32)
ALERT_SHADOW = (18, 48, 0.40)

# Full card
CARD_W, CARD_H = 348, 281
CARD_RADIUS = 18
CARD_PAD = 14
HEADER_TOP = 2           # extra space above the header labels
HEADER_LABEL_H = 17
HEADER_VALUE_H = 28
HEADER_BOTTOM = 14       # header to tiles
GAP = 8                  # between tiles and header columns

# Tile
TILE_W, TILE_H = 156, 92
TILE_RADIUS = 12
TILE_INSET = 12          # text and bar from the tile's sides
NAME_TOP = 10
NAME_H = 18
NAME_RIGHT = 52          # name is elided this far from the right edge
ICON = 14
ICON_INSET = 12          # from right and top
MORE_RIGHT = 32          # "more" icon's right edge from the tile's right
TIME_BOTTOM = 17
TIME_H = 32
DETAIL_BOTTOM = 20       # "of 25:00" and end time
DETAIL_H = 17
BAR_H = 3
BAR_BOTTOM = 8
BAR_RADIUS = 1.5
PAUSED_OUTLINE = 1.5
FOCUS_RING = 2
FOCUS_GAP = 2

# Compact strip
STRIP_W, STRIP_H = 348, 44
STRIP_RADIUS = 12
STRIP_PAD_L, STRIP_PAD_R = 14, 8
PILL_W, PILL_H = 62, 28
PILL_RADIUS = 7
PILL_GAP = 6

# Alert
ALERT_W, ALERT_H = 380, 150
ALERT_RADIUS = 18
ALERT_PAD = 20
ALERT_DETAIL_GAP = 4
ALERT_BUTTONS_GAP = 18
BUTTON_H = 36
BUTTON_PAD = 14
BUTTON_RADIUS = 9
BUTTON_GAP = 8
MULTI_TITLE_GAP = 12
ROW_GAP = 8
ROW_RADIUS = 12
ROW_PAD = (8, 8, 8, 12)  # top, right, bottom, left
ROW_INNER_GAP = 6
ROW_BUTTON_H = 30
ROW_BUTTON_PAD = 9

# Settings
ED_W = 348
ED_PAD = 16
ED_LABEL_W = 60
ED_ROW_GAP = 10
ED_COL_GAP = 8
INPUT_H = 32
INPUT_RADIUS = 8
INPUT_PAD = 10
UNIT_GAP = 4
QT_EDIT_MARGIN = 2
SEG_PAD = 3
SEG_RADIUS = 6
PRESET_H = 28
PRESET_GAP = 6
LEN_GAP = 6
SWATCH = 24
SWATCH_GAP = 10
SWATCH_PAD = 3
SWATCH_RING_GAP = 2
SWATCH_RING = 2
TOGGLE_W, TOGGLE_H = 32, 18
TOGGLE_KNOB = 12
TOGGLE_GAP = 8
ED_BUTTONS_TOP = 6
PRESETS_MIN = [5, 15, 25, 60]
NAME_MAX = 30

HIT_SLOP = 4             # extra click area around small targets

# Tray menu, tooltips, app icon (icon values are fractions of its size)
MENU_RADIUS = 8
ICON_SIZES = [16, 20, 24, 32, 48, 64, 256]
ICON_RADIUS = 0.22
ICON_PAD = 0.17
ICON_GAP = 0.08
ICON_CELL_RADIUS = 0.25

# Durations (ms unless noted)
FADE_MS = 120
PULSE_CYCLE_MS = 2000
PULSE_FOR_S = 60
PULSE_FRAME_MS = 33
SAVE_EVERY_S = 30
GAP_S = 90
SHOT_DELAY_MS = 400
SNOOZE_MIN = 5
LATE_S = 60

# Type: (pixel size, line height, weight)
TYPE = {
    "tile_time": (32, 32, "semibold"),
    "alert_title": (28, 32, "semibold"),
    "header_value": (22, 28, "semibold"),
    "alert_detail": (15, 20, "medium"),
    "row_name": (15, 20, "semibold"),
    "strong": (14, 18, "semibold"),
    "input": (14, 18, "medium"),
    "label": (13, 17, "medium"),
    "small_button": (13, 17, "semibold"),
    "strip_small": (12, 16, "semibold"),
}

_families: dict[str, str] = {}


def assets_dir() -> Path:
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    return root / "assets"


def load_fonts() -> None:
    for weight, file in (("medium", "Barlow-Medium.ttf"), ("semibold", "Barlow-SemiBold.ttf")):
        fid = QFontDatabase.addApplicationFont(str(assets_dir() / "fonts" / file))
        fams = QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
        _families[weight] = fams[0] if fams else "Segoe UI"


def font(role: str) -> QFont:
    size, _, weight = TYPE[role]
    f = QFont(_families.get(weight, "Segoe UI"))
    f.setPixelSize(size)
    f.setWeight(QFont.Weight.DemiBold if weight == "semibold" else QFont.Weight.Medium)
    f.setFeature(QFont.Tag("tnum"), 1)
    f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    return f


def line_height(role: str) -> int:
    return TYPE[role][1]


def stylesheet() -> str:
    """Qt style sheet for the settings panel, menus and tooltips."""
    return f"""
    QToolTip {{ background:{CARD}; color:{TEXT}; border:1px solid {LINE}; padding:4px 6px; }}
    QMenu {{ background:{CARD}; color:{TEXT}; border:1px solid {LINE}; border-radius:{MENU_RADIUS}px; padding:4px; }}
    QMenu::item {{ padding:6px 18px 6px 12px; border-radius:6px; }}
    QMenu::item:selected {{ background:{TILE}; }}
    QMenu::item:disabled {{ color:{MUTED}; }}
    QMenu::separator {{ height:1px; background:{LINE}; margin:4px 6px; }}
    QMenu::indicator {{ width:12px; height:12px; }}
    #editor QLabel {{ color:{MUTED}; }}
    #editor QLabel#unit {{ color:{MUTED}; }}
    #editor QLabel#toggleText {{ color:{TEXT}; }}
    #editor QLineEdit {{ background:transparent; color:{TEXT}; border:0; padding:0; selection-background-color:{LINE}; }}
    #editor #field {{ background:{TILE}; border-radius:{INPUT_RADIUS}px; }}
    #editor #seg {{ background:{TILE}; border-radius:{INPUT_RADIUS}px; }}
    #editor #seg QPushButton {{ background:transparent; color:{MUTED}; border:0; border-radius:{SEG_RADIUS}px; }}
    #editor #seg QPushButton:checked {{ background:{TEXT}; color:{INK}; }}
    #editor QPushButton#preset {{ background:{TILE}; color:{TEXT}; border:0; border-radius:{INPUT_RADIUS}px; }}
    #editor QPushButton#preset:checked {{ background:{TEXT}; color:{INK}; }}
    #editor QPushButton#primary {{ background:{TEXT}; color:{INK}; border:0; border-radius:{BUTTON_RADIUS}px; padding:0 {BUTTON_PAD}px; }}
    #editor QPushButton#secondary {{ background:{TILE}; color:{TEXT}; border:0; border-radius:{BUTTON_RADIUS}px; padding:0 {BUTTON_PAD}px; }}
    #editor QPushButton:focus, #editor #field:focus {{ outline:none; }}
    """
