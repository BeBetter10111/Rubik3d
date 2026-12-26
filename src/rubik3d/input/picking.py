"""Mouse ray against the cube's bounding box."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..render.camera import Camera, Viewport

HALF = 1.5


@dataclass(frozen=True)
class Hit:
    point: np.ndarray
    normal: np.ndarray
    cubie: tuple[int, int, int]


def mouse_ray(
    camera: Camera, viewport: Viewport, x: float, y: float
) -> tuple[np.ndarray, np.ndarray]:
    ndc = np.array([2 * x / viewport.width - 1, 1 - 2 * y / viewport.height, 1.0, 1.0])
    far = np.linalg.inv(camera.view_projection(viewport)) @ ndc
    direction = far[:3] / far[3] - camera.eye
    return camera.eye, direction / np.linalg.norm(direction)


def pick(origin: np.ndarray, direction: np.ndarray) -> Hit | None:
    with np.errstate(divide="ignore", invalid="ignore"):
        t1 = (-HALF - origin) / direction
        t2 = (HALF - origin) / direction
    # Rays parallel to a slab: always inside it, or never.
    parallel = np.abs(direction) < 1e-12
    if np.any(parallel & (np.abs(origin) > HALF)):
        return None
    near = np.where(parallel, -np.inf, np.minimum(t1, t2))
    far = np.where(parallel, np.inf, np.maximum(t1, t2))
    axis = int(np.argmax(near))
    if near[axis] > np.min(far) or near[axis] < 0:
        return None
    point = origin + near[axis] * direction
    normal = np.zeros(3)
    normal[axis] = -np.sign(direction[axis])
    layers = np.clip(np.rint(point), -1, 1).astype(int)
    layers[axis] = int(normal[axis])
    return Hit(point, normal, tuple(layers.tolist()))


def project(camera: Camera, viewport: Viewport, point: np.ndarray) -> np.ndarray:
    """World point to window coordinates."""
    clip = camera.view_projection(viewport) @ np.append(point, 1.0)
    ndc = clip[:2] / clip[3]
    return np.array([(ndc[0] + 1) * viewport.width / 2, (1 - ndc[1]) * viewport.height / 2])
