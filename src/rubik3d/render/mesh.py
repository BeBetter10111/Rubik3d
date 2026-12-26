"""Procedural meshes: rounded cubie body and rounded sticker plate."""

from __future__ import annotations

import numpy as np

BODY_SIZE = 0.96
BODY_RADIUS = 0.08
STICKER_SIZE = 0.82
STICKER_RADIUS = 0.12
STICKER_HEIGHT = 0.01

Mesh = tuple[np.ndarray, np.ndarray]  # float32 (n, 6) position+normal, uint32 indices


def rounded_box(size: float = BODY_SIZE, radius: float = BODY_RADIUS, steps: int = 5) -> Mesh:
    half = size / 2
    inner = half - radius
    # Spacing by tangent gives evenly distributed angles on the rounded edges.
    offsets = radius * np.tan(np.linspace(0, np.pi / 4, steps))
    ticks = np.concatenate([-(inner + offsets)[::-1], inner + offsets])
    n = len(ticks)
    vertices, indices = [], []
    for axis in range(3):
        for sign in (-1, 1):
            b, c = (axis + 1) % 3, (axis + 2) % 3
            points = np.empty((n * n, 3))
            points[:, axis] = sign * half
            points[:, b] = np.repeat(ticks, n)
            points[:, c] = np.tile(ticks, n)
            core = np.clip(points, -inner, inner)
            normals = points - core
            normals /= np.linalg.norm(normals, axis=1, keepdims=True)
            base = sum(len(v) for v in vertices)
            vertices.append(np.hstack([core + radius * normals, normals]))
            for i in range(n - 1):
                for j in range(n - 1):
                    p = base + i * n + j
                    quad = [p, p + n, p + n + 1, p, p + n + 1, p + 1]
                    indices.extend(quad if sign > 0 else quad[::-1])
    return np.vstack(vertices).astype(np.float32), np.array(indices, dtype=np.uint32)


def sticker_plate(steps: int = 8) -> Mesh:
    """Plate lying on z = 0 and facing +z."""
    inner = STICKER_SIZE / 2 - STICKER_RADIUS
    outline, outward = [], []
    for corner, (sx, sy) in enumerate([(1, 1), (-1, 1), (-1, -1), (1, -1)]):
        for angle in corner * np.pi / 2 + np.linspace(0, np.pi / 2, steps):
            direction = np.array([np.cos(angle), np.sin(angle)])
            outward.append(direction)
            outline.append(np.array([sx, sy]) * inner + STICKER_RADIUS * direction)
    n = len(outline)
    vertices = [[0, 0, STICKER_HEIGHT, 0, 0, 1]]
    vertices += [[*p, STICKER_HEIGHT, 0, 0, 1] for p in outline]
    for z in (0.0, STICKER_HEIGHT):
        vertices += [[*p, z, *d, 0] for p, d in zip(outline, outward, strict=True)]
    indices = []
    for i in range(n):
        j = (i + 1) % n
        low, high = 1 + n, 1 + 2 * n
        indices += [0, 1 + i, 1 + j]
        indices += [low + i, low + j, high + j, low + i, high + j, high + i]
    return np.array(vertices, dtype=np.float32), np.array(indices, dtype=np.uint32)
