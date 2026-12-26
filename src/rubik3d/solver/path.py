"""A verified solution that can be followed move by move."""

from __future__ import annotations

from ..core.cube import Cube
from ..core.moves import Move


class SolutionPath:
    def __init__(self, cube: Cube, moves: list[Move]) -> None:
        """Replays the moves on a copy; raises ValueError when they do not solve the cube."""
        self.moves = moves
        self._index: dict[str, int] = {}
        replay = cube.copy()
        for i, move in enumerate(moves):
            self._index[replay.facelets()] = i
            replay.apply(move)
        if not replay.is_solved():
            raise ValueError("Solution does not solve the cube")

    def next_move(self, facelets: str) -> Move | None:
        """The next move if the cube is still on this path."""
        index = self._index.get(facelets)
        return None if index is None else self.moves[index]

    def remaining(self, facelets: str) -> list[Move]:
        return self.moves[self._index[facelets] :]
