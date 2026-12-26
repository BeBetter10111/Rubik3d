"""Unlimited undo/redo of moves."""

from __future__ import annotations

from .moves import Move


class History:
    def __init__(self, done: list[Move] | None = None, undone: list[Move] | None = None) -> None:
        self.done: list[Move] = done or []
        self.undone: list[Move] = undone or []

    def record(self, move: Move) -> None:
        self.done.append(move)
        self.undone.clear()

    def undo(self) -> Move | None:
        """Pop the last move and return the move that reverts it."""
        if not self.done:
            return None
        move = self.done.pop()
        self.undone.append(move)
        return move.inverse()

    def redo(self) -> Move | None:
        if not self.undone:
            return None
        move = self.undone.pop()
        self.done.append(move)
        return move

    def clear(self) -> None:
        self.done.clear()
        self.undone.clear()

    @property
    def turn_count(self) -> int:
        """Whole-cube rotations do not count as turns."""
        return sum(not move.is_rotation for move in self.done)
