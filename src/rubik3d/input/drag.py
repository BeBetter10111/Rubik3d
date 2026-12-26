"""Turn a mouse drag on the cube into a layer rotation."""

from __future__ import annotations

from math import pi

import numpy as np

from ..core.moves import Move, move_from_layer
from ..render.camera import Camera, Viewport
from ..render.renderer import LayerOffset
from .picking import Hit, project

THRESHOLD_PIXELS = 8.0
WORLD_PER_RADIAN = 1.5
FLICK_SPEED = 5.0  # rad/s
FLICK_WINDOW = 0.08  # seconds of motion used to measure speed
PROBE = 0.1
MIN_PIXELS_PER_UNIT = 25.0  # avoids wild spinning on faces seen almost edge-on


class LayerDrag:
    def __init__(
        self,
        hit: Hit,
        start: tuple[float, float],
        camera: Camera,
        viewport: Viewport,
        dpi_scale: float = 1.0,
        sensitivity: float = 1.0,
    ) -> None:
        self.start = np.array(start, dtype=float)
        self.threshold = THRESHOLD_PIXELS * dpi_scale
        self.sensitivity = sensitivity
        self.hit = hit
        self.layer: tuple[int, int] | None = None  # (axis, layer) once decided
        self.angle = 0.0  # about the positive axis
        self._samples: list[tuple[float, float]] = []

        # Each candidate: signed tangent direction and its screen vector per world unit.
        normal_axis = int(np.argmax(np.abs(hit.normal)))
        origin = project(camera, viewport, hit.point)
        self._candidates = []
        for axis in range(3):
            if axis == normal_axis:
                continue
            for sign in (1.0, -1.0):
                direction = np.zeros(3)
                direction[axis] = sign
                screen = project(camera, viewport, hit.point + PROBE * direction) - origin
                self._candidates.append((direction, screen / PROBE))

    def move(self, x: float, y: float, now: float) -> None:
        delta = np.array([x, y]) - self.start
        if self.layer is None:
            if np.linalg.norm(delta) <= self.threshold:
                return
            self._decide(delta)
        pixels = float(delta @ self._screen_unit) - self._dead_zone
        world = pixels / self._pixels_per_unit
        self.angle = self._sign * world / WORLD_PER_RADIAN * self.sensitivity
        self._samples.append((now, self.angle))
        while len(self._samples) > 2 and now - self._samples[1][0] > FLICK_WINDOW:
            self._samples.pop(0)

    def _decide(self, delta: np.ndarray) -> None:
        def match(candidate: tuple[np.ndarray, np.ndarray]) -> float:
            return float(delta @ candidate[1]) / max(float(np.linalg.norm(candidate[1])), 1e-6)

        direction, screen = max(self._candidates, key=match)
        length = max(float(np.linalg.norm(screen)), 1e-6)
        self._screen_unit = screen / length
        self._pixels_per_unit = max(length, MIN_PIXELS_PER_UNIT)
        # Start from zero so the layer does not jump when the threshold is crossed.
        self._dead_zone = float(delta @ self._screen_unit)
        turn_axis = np.cross(self.hit.normal, direction)
        axis = int(np.argmax(np.abs(turn_axis)))
        self._sign = float(np.sign(turn_axis[axis]))
        self.layer = (axis, self.hit.cubie[axis])

    @property
    def offset(self) -> LayerOffset | None:
        if self.layer is None:
            return None
        return LayerOffset(self.layer[0], (self.layer[1],), self.angle)

    def _speed(self, now: float) -> float:
        # Holding still before releasing is not a flick.
        recent = [s for s in self._samples if now - s[0] <= FLICK_WINDOW]
        if len(recent) < 2 or recent[-1][0] - recent[0][0] < 1e-3:
            return 0.0
        return (recent[-1][1] - recent[0][1]) / (recent[-1][0] - recent[0][0])

    def release(self, now: float) -> tuple[Move | None, LayerOffset | None]:
        """Final move, and the visual offset left to animate after that move is applied."""
        if self.layer is None:
            return None, None
        quarters = round(self.angle / (pi / 2))
        speed = self._speed(now)
        if speed > FLICK_SPEED:
            quarters = max(quarters, 1)
        elif speed < -FLICK_SPEED:
            quarters = min(quarters, -1)
        axis, layer = self.layer
        remaining = LayerOffset(axis, (layer,), self.angle - quarters * pi / 2)
        return move_from_layer(axis, layer, quarters), remaining
