"""Rectangles and text collected as quads. Uses Pillow for glyphs, no OpenGL."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from ..resources import resource_path

Color = tuple[float, float, float, float]
FONT_FILES = {False: "BeVietnamPro-Regular.ttf", True: "BeVietnamPro-SemiBold.ttf"}
ATLAS_SIZE = 2048
QUAD_FLOATS = 18
NO_CLIP = (-1e6, -1e6, 1e6, 1e6)


@dataclass(frozen=True)
class Rect:
    x: float
    y: float
    w: float
    h: float

    def contains(self, x: float, y: float) -> bool:
        return self.x <= x < self.x + self.w and self.y <= y < self.y + self.h

    def inset(self, amount: float) -> Rect:
        return Rect(self.x + amount, self.y + amount, self.w - 2 * amount, self.h - 2 * amount)

    @property
    def center(self) -> tuple[float, float]:
        return self.x + self.w / 2, self.y + self.h / 2


@lru_cache(maxsize=32)
def load_font(size: int, bold: bool) -> ImageFont.FreeTypeFont:
    # From memory: FreeType cannot always open non-ASCII paths on Windows.
    path = resource_path(f"fonts/{FONT_FILES[bold]}")
    with path.open("rb") as file:
        return ImageFont.truetype(file, size, layout_engine=ImageFont.Layout.BASIC)


@lru_cache(maxsize=4096)
def advance(char: str, size: int, bold: bool) -> float:
    if char == " ":
        return size * 0.3  # the font's own space nearly closes up at small sizes
    return load_font(size, bold).getlength(char)


def text_width(text: str, size: int, bold: bool = False) -> float:
    return sum(advance(char, size, bold) for char in text)


def wrap_text(text: str, width: float, size: int, bold: bool = False) -> list[str]:
    lines: list[str] = []
    for word in text.split():
        if lines and text_width(f"{lines[-1]} {word}", size, bold) <= width:
            lines[-1] += f" {word}"
        else:
            lines.append(word)
    return lines


@dataclass(frozen=True)
class Glyph:
    u: int
    v: int
    w: int
    h: int
    dx: int
    dy: int


class GlyphAtlas:
    """Glyphs rasterized on first use and packed in rows."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.image = Image.new("L", (ATLAS_SIZE, ATLAS_SIZE))
        self.glyphs: dict[tuple[str, int, bool], Glyph] = {}
        self.dirty = True
        self.full = False
        self._x = self._y = self._row = 0

    def get(self, char: str, size: int, bold: bool) -> Glyph:
        key = (char, size, bold)
        glyph = self.glyphs.get(key)
        if glyph is None:
            glyph = self.glyphs[key] = self._add(char, size, bold)
        return glyph

    def _add(self, char: str, size: int, bold: bool) -> Glyph:
        font = load_font(size, bold)
        left, top, right, bottom = (int(v) for v in font.getbbox(char))
        w, h = right - left, bottom - top
        if w <= 0 or h <= 0:
            return Glyph(0, 0, 0, 0, 0, 0)
        if self._x + w + 1 > ATLAS_SIZE:
            self._x, self._y, self._row = 0, self._y + self._row + 1, 0
        if self._y + h + 1 > ATLAS_SIZE:
            self.full = True  # started over at the next frame
            return Glyph(0, 0, 0, 0, 0, 0)
        ImageDraw.Draw(self.image).text((self._x - left, self._y - top), char, 255, font)
        glyph = Glyph(self._x, self._y, w, h, left, top)
        self._x += w + 1
        self._row = max(self._row, h)
        self.dirty = True
        return glyph


class DrawList:
    def __init__(self) -> None:
        self.atlas = GlyphAtlas()
        self.quads: list[tuple[float, ...]] = []
        self.clip = NO_CLIP

    def clear(self) -> None:
        self.quads.clear()
        self.clip = NO_CLIP
        if self.atlas.full:
            self.atlas.reset()

    def set_clip(self, rect: Rect | None) -> None:
        self.clip = NO_CLIP if rect is None else (rect.x, rect.y, rect.x + rect.w, rect.y + rect.h)

    def rect(self, rect: Rect, color: Color, radius: float = 0.0) -> None:
        self.quads.append(
            (rect.x, rect.y, rect.w, rect.h, 0, 0, 0, 0, *color, *self.clip, radius, 0)
        )

    def text(
        self, x: float, y: float, text: str, size: int, color: Color, bold: bool = False
    ) -> None:
        """Text with its line box starting at y."""
        y = round(y)
        for char in text:
            glyph = self.atlas.get(char, size, bold)
            if glyph.w:
                # Whole pixels keep the glyphs sharp.
                self.quads.append(
                    (
                        round(x) + glyph.dx,
                        y + glyph.dy,
                        glyph.w,
                        glyph.h,
                        glyph.u,
                        glyph.v,
                        glyph.w,
                        glyph.h,
                        *color,
                        *self.clip,
                        0,
                        1,
                    )
                )
            x += advance(char, size, bold)

    def text_centered(
        self, center: tuple[float, float], text: str, size: int, color: Color, bold: bool = False
    ) -> None:
        # Capital letters look centered when the box around them is, not the full line height.
        _, top, _, bottom = load_font(size, bold).getbbox("H")
        x = center[0] - text_width(text, size, bold) / 2
        self.text(x, center[1] - (top + bottom) / 2, text, size, color, bold)

    def array(self) -> np.ndarray:
        return np.array(self.quads, dtype=np.float32).reshape(-1, QUAD_FLOATS)
