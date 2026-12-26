"""Action queue and layer animation, driven by delta time."""

from __future__ import annotations

from collections import deque
from collections.abc import Callable
from math import pi

from ..core.moves import Move
from ..core.session import Action
from .renderer import LayerOffset

HALF_TURN_FACTOR = 1.5
FAST_QUEUE = 3


def ease_out(t: float) -> float:
    return 1 - (1 - t) ** 3


class Animator:
    def __init__(self, execute: Callable[[Action], Move | None]) -> None:
        self.execute = execute
        self.queue: deque[Action] = deque()
        self.quarter_seconds = 0.15
        self._start: LayerOffset | None = None  # offset at the beginning of the animation
        self._duration = 0.0
        self._progress = 0.0

    @property
    def animating(self) -> bool:
        return self._start is not None

    @property
    def busy(self) -> bool:
        return self.animating or bool(self.queue)

    @property
    def offset(self) -> LayerOffset | None:
        if self._start is None:
            return None
        angle = self._start.angle * (1 - ease_out(self._progress))
        return LayerOffset(self._start.axis, self._start.layers, angle)

    def push(self, action: Action) -> None:
        self.queue.append(action)

    def clear(self) -> None:
        self.queue.clear()
        self._start = None

    def settle(self, offset: LayerOffset) -> None:
        """Animate an offset back to zero, starting exactly at the given angle."""
        quarters = abs(offset.angle) / (pi / 2)
        if quarters < 1e-4:
            self._start = None
            return
        self._start = offset
        # Half turns take 1.5x; short remainders of a drag take proportionally less.
        factor = quarters if quarters <= 1 else 1 + (quarters - 1) * (HALF_TURN_FACTOR - 1)
        self._duration = self.quarter_seconds * max(factor, 0.3)
        self._progress = 0.0

    def update(self, dt: float) -> None:
        while True:
            if self._start is None:
                if not self._start_next():
                    return
            speed = 2.0 if len(self.queue) >= FAST_QUEUE else 1.0
            needed = (1 - self._progress) * self._duration / speed
            if dt < needed:
                self._progress += dt * speed / self._duration
                return
            dt -= needed
            self._start = None

    def _start_next(self) -> bool:
        while self.queue:
            move = self.execute(self.queue.popleft())
            if move is not None:
                angle = -move.quarter_turns * pi / 2
                self.settle(LayerOffset(move.axis, move.layers, angle))
                return True
        return False
