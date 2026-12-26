"""Colors and base sizes. Sizes are for font size 18 at 100% scale."""

from __future__ import annotations

from .draw import Color


def _hex(value: str, alpha: float = 1.0) -> Color:
    r, g, b = (int(value[i : i + 2], 16) / 255 for i in (0, 2, 4))
    return r, g, b, alpha


BASE_FONT = 18
SMALL, NORMAL, TITLE, TIMER = 14, 16, 22, 64

BAR = _hex("12161D")
PANEL = _hex("171C25")
CARD = _hex("1D2430")
OUTLINE = _hex("323C4C")
DIM = _hex("000000", 0.55)
BUTTON = _hex("29323F")
BUTTON_HOVER = _hex("364252")
BUTTON_DOWN = _hex("1F2731")
BUTTON_DISABLED = _hex("1C222C")
ACCENT = _hex("2F7DD1")
ACCENT_HOVER = _hex("3F8EE4")
DANGER = _hex("B3372F")
DANGER_HOVER = _hex("CB453C")
TEXT = _hex("E8ECF2")
MUTED = _hex("9AA7B8")
FAINT = _hex("5F6B7B")
WARNING = _hex("F2B84B")
ALERT = _hex("FF6B5E")
GOOD = _hex("6FD08C")
WHITE = _hex("FFFFFF")
SHADOW = _hex("000000", 0.75)

BAR_HEIGHT = 52
PANEL_WIDTH = 300
PADDING = 14
GAP = 8
ROW = 36
RADIUS = 7
STATUS_HEIGHT = 84  # room kept under the cube for messages
TIMER_HEIGHT = 96
