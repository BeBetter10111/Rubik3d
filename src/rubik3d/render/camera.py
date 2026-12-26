"""Orbit camera. The same matrices drive both drawing and mouse picking."""

from __future__ import annotations

from dataclasses import dataclass
from math import cos, radians, sin, tan

import numpy as np

FOV = 40.0
DEFAULT_YAW, DEFAULT_PITCH, DEFAULT_DISTANCE = 35.0, 28.0, 8.6
MAX_PITCH = 85.0
MIN_DISTANCE, MAX_DISTANCE = 5.5, 16.0
NEAR, FAR = 0.5, 40.0
DEGREES_PER_PIXEL = 0.4


@dataclass
class Viewport:
    """Window size and the part not covered by panels, all in window coordinates."""

    width: float
    height: float
    x: float = 0.0
    y: float = 0.0
    free_width: float = 0.0
    free_height: float = 0.0

    def __post_init__(self) -> None:
        self.free_width = self.free_width or self.width
        self.free_height = self.free_height or self.height


class Camera:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.yaw = DEFAULT_YAW
        self.pitch = DEFAULT_PITCH
        self.distance = DEFAULT_DISTANCE

    def orbit(self, dx: float, dy: float, sensitivity: float = 1.0) -> None:
        self.yaw = (self.yaw - dx * DEGREES_PER_PIXEL * sensitivity) % 360
        pitch = self.pitch + dy * DEGREES_PER_PIXEL * sensitivity
        self.pitch = max(-MAX_PITCH, min(MAX_PITCH, pitch))

    def zoom(self, steps: float) -> None:
        self.distance = max(MIN_DISTANCE, min(MAX_DISTANCE, self.distance * 0.9**steps))

    @property
    def eye(self) -> np.ndarray:
        yaw, pitch = radians(self.yaw), radians(self.pitch)
        direction = np.array([cos(pitch) * sin(yaw), sin(pitch), cos(pitch) * cos(yaw)])
        return direction * self.distance

    @property
    def basis(self) -> np.ndarray:
        """Rows: right, up, backward."""
        back = self.eye / self.distance
        right = np.cross([0.0, 1.0, 0.0], back)
        right /= np.linalg.norm(right)
        return np.array([right, np.cross(back, right), back])

    @property
    def light(self) -> np.ndarray:
        right, up, _ = self.basis
        return self.eye + (up * 0.45 - right * 0.25) * self.distance

    def view(self) -> np.ndarray:
        matrix = np.eye(4)
        matrix[:3, :3] = self.basis
        matrix[2, 3] = -self.distance
        return matrix

    def projection(self, viewport: Viewport) -> np.ndarray:
        """Perspective fitted to the free area, then mapped into the full window."""
        aspect = viewport.free_width / viewport.free_height
        focal = 1 / tan(radians(FOV) / 2)
        if aspect < 1:
            focal *= aspect  # keep the cube inside a narrow area
        perspective = np.zeros((4, 4))
        perspective[0, 0] = focal / aspect
        perspective[1, 1] = focal
        perspective[2, 2] = (FAR + NEAR) / (NEAR - FAR)
        perspective[2, 3] = 2 * FAR * NEAR / (NEAR - FAR)
        perspective[3, 2] = -1
        window = np.eye(4)
        window[0, 0] = viewport.free_width / viewport.width
        window[1, 1] = viewport.free_height / viewport.height
        window[0, 3] = 2 * (viewport.x + viewport.free_width / 2) / viewport.width - 1
        window[1, 3] = 1 - 2 * (viewport.y + viewport.free_height / 2) / viewport.height
        return window @ perspective

    def view_projection(self, viewport: Viewport) -> np.ndarray:
        return self.projection(viewport) @ self.view()
