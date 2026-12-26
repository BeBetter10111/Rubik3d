"""Random scrambles."""

from __future__ import annotations

import random

from .cube import Cube
from .moves import SUFFIX_TURNS, Move

SCRAMBLE_LENGTH = 25
OPPOSITE = {"U": "D", "D": "U", "R": "L", "L": "R", "F": "B", "B": "F"}


def generate_scramble(seed: int | None = None, length: int = SCRAMBLE_LENGTH) -> list[Move]:
    rng = random.Random(seed)
    while True:
        moves: list[Move] = []
        while len(moves) < length:
            face = rng.choice("URFDLB")
            if moves and moves[-1].base == face:
                continue
            if len(moves) > 1 and moves[-2].base == face and moves[-1].base == OPPOSITE[face]:
                continue
            moves.append(Move(face, rng.choice(list(SUFFIX_TURNS.values()))))
        if not Cube().apply_all(moves).is_solved():
            return moves
