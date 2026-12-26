"""Minimal immediate-mode widgets: call them every frame, they return what the player did."""

from __future__ import annotations

from enum import Enum, auto

from . import theme
from .draw import Color, DrawList, Rect, text_width, wrap_text


class Style(Enum):
    NORMAL = auto()
    PRIMARY = auto()
    DANGER = auto()


_COLORS = {
    Style.NORMAL: (theme.BUTTON, theme.BUTTON_HOVER),
    Style.PRIMARY: (theme.ACCENT, theme.ACCENT_HOVER),
    Style.DANGER: (theme.DANGER, theme.DANGER_HOVER),
}


class Ui:
    def __init__(self) -> None:
        self.draw = DrawList()
        self.scale = 1.0
        self.width = self.height = 1.0
        self.mouse = (-1.0, -1.0)
        self.active: str | None = None  # widget the mouse button went down on
        self.interactive = True  # False while drawing what lies under a popup
        self._pressed = self._released = False
        self._wheel = 0.0
        self._regions: list[Rect] = []
        self._previous_regions: list[Rect] = []
        self._tooltip = ""

    # Events, called between frames

    def captures(self, x: float, y: float) -> bool:
        """True when the point belongs to the interface as last drawn, not to the cube."""
        return any(region.contains(x, y) for region in self._previous_regions)

    def press(self) -> None:
        self._pressed = True

    def release(self) -> None:
        self._released = True

    def wheel(self, steps: float) -> None:
        self._wheel += steps

    def cancel(self) -> None:
        """Forget a press in progress, for instance when the window loses focus."""
        self.active = None
        self._pressed = self._released = False

    # Frame

    def begin(self, width: float, height: float, scale: float, mouse: tuple[float, float]) -> None:
        self.width, self.height, self.scale, self.mouse = width, height, scale, mouse
        self.draw.clear()
        self._regions = []
        self._tooltip = ""
        self.interactive = True

    def end(self) -> None:
        if self._tooltip:
            self._draw_tooltip()
        if self._released:
            self.active = None
        self._pressed = self._released = False
        self._wheel = 0.0
        self._previous_regions = self._regions

    def px(self, value: float) -> float:
        return round(value * self.scale)

    def font(self, size: float) -> int:
        return max(8, round(size * self.scale))

    def region(self, rect: Rect) -> None:
        """Mark an area whose mouse events must not reach the cube."""
        self._regions.append(rect)

    def hovered(self, rect: Rect) -> bool:
        return self.interactive and rect.contains(*self.mouse)

    def _clicked(self, name: str, rect: Rect, enabled: bool = True) -> bool:
        hovered = self.hovered(rect)
        if hovered and self._pressed and enabled:
            self.active = name
        return hovered and self._released and self.active == name and enabled

    # Drawing helpers

    def panel(self, rect: Rect, color: Color, radius: float = 0.0, outline: bool = False) -> None:
        if outline:
            self.draw.rect(rect, theme.OUTLINE, self.px(radius))
            rect = rect.inset(1)
        self.draw.rect(rect, color, self.px(radius))

    def label(
        self,
        x: float,
        y: float,
        text: str,
        size: float = theme.NORMAL,
        color: Color = theme.TEXT,
        bold: bool = False,
    ) -> float:
        """Draw text and return its width."""
        font = self.font(size)
        self.draw.text(x, y, text, font, color, bold)
        return text_width(text, font, bold)

    def paragraph(
        self,
        x: float,
        y: float,
        width: float,
        text: str,
        size: float = theme.NORMAL,
        color: Color = theme.TEXT,
    ) -> float:
        """Draw wrapped text and return its height."""
        font = self.font(size)
        line = round(font * 1.4)
        lines = wrap_text(text, width, font)
        for i, part in enumerate(lines):
            self.draw.text(x, y + i * line, part, font, color)
        return len(lines) * line

    # Widgets

    def button(
        self,
        name: str,
        rect: Rect,
        text: str,
        style: Style = Style.NORMAL,
        disabled_reason: str = "",
        size: float = theme.NORMAL,
    ) -> bool:
        """A non-empty reason disables the button and becomes its tooltip."""
        enabled = not disabled_reason
        clicked = self._clicked(name, rect, enabled)
        normal, hover = _COLORS[style]
        color, text_color = normal, theme.TEXT
        if not enabled:
            color, text_color = theme.BUTTON_DISABLED, theme.FAINT
            if self.hovered(rect):
                self._tooltip = disabled_reason
        elif self.hovered(rect):
            color = theme.BUTTON_DOWN if self.active == name else hover
        self.draw.rect(rect, color, self.px(theme.RADIUS))
        self.draw.text_centered(rect.center, text, self.font(size), text_color)
        return clicked

    def segments(self, name: str, rect: Rect, options: list[str], selected: int) -> int:
        """Exclusive choice; returns the selected index."""
        self.draw.rect(rect, theme.BUTTON_DISABLED, self.px(theme.RADIUS))
        width = rect.w / len(options)
        for i in range(len(options)):
            part = Rect(rect.x + i * width, rect.y, width, rect.h)
            if self._clicked(f"{name}{i}", part):
                selected = i
        for i, option in enumerate(options):
            part = Rect(rect.x + i * width, rect.y, width, rect.h)
            if i == selected:
                self.draw.rect(part, theme.ACCENT, self.px(theme.RADIUS))
            elif self.hovered(part):
                self.draw.rect(part, theme.BUTTON_HOVER, self.px(theme.RADIUS))
            color = theme.WHITE if i == selected else theme.MUTED
            self.draw.text_centered(part.center, option, self.font(theme.NORMAL), color)
        return selected

    def checkbox(self, name: str, rect: Rect, checked: bool) -> bool:
        """Switch drawn at the right end of the row; the whole row is clickable."""
        if self._clicked(name, rect):
            checked = not checked
        height = self.px(22)
        track = Rect(
            rect.x + rect.w - self.px(42), rect.y + (rect.h - height) / 2, self.px(42), height
        )
        color = theme.ACCENT if checked else theme.BUTTON
        if self.hovered(rect):
            color = theme.ACCENT_HOVER if checked else theme.BUTTON_HOVER
        self.draw.rect(track, color, height / 2)
        knob = height - self.px(6)
        x = track.x + track.w - knob - self.px(3) if checked else track.x + self.px(3)
        self.draw.rect(Rect(x, track.y + self.px(3), knob, knob), theme.WHITE, knob / 2)
        return checked

    def slider(
        self, name: str, rect: Rect, value: float, low: float, high: float, step: float
    ) -> float:
        if self.hovered(rect) and self._pressed:
            self.active = name
        knob = self.px(18)
        if self.active == name:
            position = (self.mouse[0] - rect.x - knob / 2) / (rect.w - knob)
            raw = low + min(max(position, 0.0), 1.0) * (high - low)
            value = min(max(round(raw / step) * step, low), high)
        fraction = (value - low) / (high - low)
        middle = rect.y + rect.h / 2
        track = Rect(rect.x, middle - self.px(3), rect.w, self.px(6))
        x = rect.x + fraction * (rect.w - knob)
        self.draw.rect(track, theme.BUTTON, self.px(3))
        self.draw.rect(Rect(rect.x, track.y, x - rect.x + knob / 2, track.h), theme.ACCENT, 3)
        hot = self.active == name or self.hovered(rect)
        self.draw.rect(
            Rect(x, middle - knob / 2, knob, knob), theme.WHITE if hot else theme.TEXT, knob / 2
        )
        return value

    def scroll(self, rect: Rect, offset: float, content_height: float) -> float:
        """Apply the wheel over rect, draw a thin scroll bar, return the clamped offset."""
        if self.hovered(rect):
            offset -= self._wheel * self.px(44)
        limit = max(0.0, content_height - rect.h)
        offset = min(max(offset, 0.0), limit)
        if limit > 0:
            height = max(rect.h * rect.h / content_height, self.px(24))
            y = rect.y + (rect.h - height) * offset / limit
            self.draw.rect(
                Rect(rect.x + rect.w - self.px(4), y, self.px(4), height),
                theme.OUTLINE,
                self.px(2),
            )
        return offset

    def _draw_tooltip(self) -> None:
        font = self.font(theme.SMALL)
        padding = self.px(9)
        lines = wrap_text(self._tooltip, self.px(260), font)
        line = round(font * 1.4)
        width = max(text_width(part, font) for part in lines) + 2 * padding
        height = len(lines) * line + 2 * padding
        x = min(self.mouse[0] + self.px(14), self.width - width - self.px(6))
        y = self.mouse[1] + self.px(20)
        if y + height > self.height:
            y = self.mouse[1] - height - self.px(8)
        self.panel(Rect(x, y, width, height), theme.CARD, theme.RADIUS, outline=True)
        for i, part in enumerate(lines):
            self.draw.text(x + padding, y + padding + i * line, part, font, theme.TEXT)
