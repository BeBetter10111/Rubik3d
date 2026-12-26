"""Cube state stored as integer positions and orientations of 26 cubies."""

from __future__ import annotations

from itertools import product

import numpy as np

from .moves import Move, parse_sequence

FACES = "URFDLB"
NORMALS: dict[str, tuple[int, int, int]] = {
    "U": (0, 1, 0),
    "R": (1, 0, 0),
    "F": (0, 0, 1),
    "D": (0, -1, 0),
    "L": (-1, 0, 0),
    "B": (0, 0, -1),
}
FACE_OF_NORMAL = {normal: face for face, normal in NORMALS.items()}

_R = (-1, 0, 1)
_POSITIONS = {
    "U": lambda i, j: (j, 1, i),
    "R": lambda i, j: (1, -i, -j),
    "F": lambda i, j: (j, -i, 1),
    "D": lambda i, j: (j, -1, -i),
    "L": lambda i, j: (-1, -i, j),
    "B": lambda i, j: (-j, -i, -1),
}
# (position, normal) of the 54 facelets in string order
FACELET_SLOTS = [(_POSITIONS[f](i, j), NORMALS[f]) for f in FACES for i in _R for j in _R]
SOLVED_FACELETS = "".join(face * 9 for face in FACES)

HOME = np.array([p for p in product(_R, repeat=3) if p != (0, 0, 0)], dtype=np.int64)
_HOME_INDEX = {tuple(int(c) for c in p): i for i, p in enumerate(HOME)}
# The same 54 slots as (cubie index, normal): where each sticker lives on a solved cube.
STICKERS = [(_HOME_INDEX[pos], normal) for pos, normal in FACELET_SLOTS]


def quarter_matrix(axis: int, quarter_turns: int) -> np.ndarray:
    """Integer rotation matrix of 90 * quarter_turns degrees about a positive axis."""
    b, c = (axis + 1) % 3, (axis + 2) % 3
    quarter = np.zeros((3, 3), dtype=np.int64)
    quarter[axis, axis] = 1
    quarter[c, b] = 1
    quarter[b, c] = -1
    return np.linalg.matrix_power(quarter, quarter_turns % 4)


class Cube:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.pos = HOME.copy()
        self.rot = np.tile(np.eye(3, dtype=np.int64), (26, 1, 1))

    def copy(self) -> Cube:
        other = Cube()
        other.pos = self.pos.copy()
        other.rot = self.rot.copy()
        return other

    def apply(self, move: Move) -> None:
        q = quarter_matrix(move.axis, move.quarter_turns)
        mask = np.isin(self.pos[:, move.axis], move.layers)
        self.pos[mask] = self.pos[mask] @ q.T
        self.rot[mask] = q @ self.rot[mask]

    def apply_all(self, moves: str | list[Move]) -> Cube:
        for move in parse_sequence(moves) if isinstance(moves, str) else moves:
            self.apply(move)
        return self

    def facelets(self) -> str:
        colors = {}
        for (cubie, normal), color in zip(STICKERS, SOLVED_FACELETS, strict=True):
            now = self.rot[cubie] @ np.array(normal)
            colors[(tuple(self.pos[cubie].tolist()), tuple(now.tolist()))] = color
        return "".join(colors[slot] for slot in FACELET_SLOTS)

    def is_solved(self) -> bool:
        return is_solved_facelets(self.facelets())

    def to_list(self) -> list[list[int]]:
        """JSON-friendly state: position followed by the 9 orientation entries per cubie."""
        return np.concatenate([self.pos, self.rot.reshape(26, 9)], axis=1).tolist()

    @classmethod
    def from_list(cls, data: list[list[int]]) -> Cube:
        """Rebuild a saved cube; raises ValueError when the data is not a real cube state."""
        raw = np.array(data)
        if raw.shape != (26, 12) or raw.dtype.kind != "i":
            raise ValueError("Bad cube data shape")
        cube = cls()
        cube.pos = raw[:, :3].astype(np.int64)
        cube.rot = raw[:, 3:].reshape(26, 3, 3).astype(np.int64)
        moved = np.einsum("nij,nj->ni", cube.rot, HOME)
        orthogonal = np.array_equal(
            cube.rot @ cube.rot.transpose(0, 2, 1), np.tile(np.eye(3, dtype=np.int64), (26, 1, 1))
        )
        if (
            not orthogonal
            or not np.all(np.rint(np.linalg.det(cube.rot)) == 1)
            or not np.array_equal(moved, cube.pos)
            or len(np.unique(cube.pos, axis=0)) != 26
        ):
            raise ValueError("Inconsistent cube data")
        return cube


def is_solved_facelets(facelets: str) -> bool:
    return all(len(set(facelets[i : i + 9])) == 1 for i in range(0, 54, 9))
