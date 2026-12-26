"""Move notation: parsing, geometry table and inverses."""

from __future__ import annotations

from dataclasses import dataclass

# base -> (axis index, affected layers, quarter turns about the positive axis)
MOVE_TABLE: dict[str, tuple[int, tuple[int, ...], int]] = {
    "R": (0, (1,), -1),
    "L": (0, (-1,), 1),
    "U": (1, (1,), -1),
    "D": (1, (-1,), 1),
    "F": (2, (1,), -1),
    "B": (2, (-1,), 1),
    "M": (0, (0,), 1),
    "E": (1, (0,), 1),
    "S": (2, (0,), -1),
    "x": (0, (-1, 0, 1), -1),
    "y": (1, (-1, 0, 1), -1),
    "z": (2, (-1, 0, 1), -1),
    "r": (0, (0, 1), -1),
    "l": (0, (-1, 0), 1),
    "u": (1, (0, 1), -1),
    "d": (1, (-1, 0), 1),
    "f": (2, (0, 1), -1),
    "b": (2, (-1, 0), 1),
}

SUFFIX_TURNS = {"": 1, "'": -1, "2": 2}
TURNS_SUFFIX = {turns: suffix for suffix, turns in SUFFIX_TURNS.items()}

SINGLE_LAYER = {
    (axis, layers[0]): base for base, (axis, layers, _) in MOVE_TABLE.items() if len(layers) == 1
}


@dataclass(frozen=True)
class Move:
    base: str
    turns: int = 1  # 1, -1 or 2 in the direction of the named move

    def __post_init__(self) -> None:
        if self.base not in MOVE_TABLE:
            raise ValueError(f"Unknown move base: {self.base!r}")
        if self.turns not in TURNS_SUFFIX:
            raise ValueError(f"Turns must be 1, -1 or 2, got {self.turns!r}")

    def __str__(self) -> str:
        return self.base + TURNS_SUFFIX[self.turns]

    @property
    def axis(self) -> int:
        return MOVE_TABLE[self.base][0]

    @property
    def layers(self) -> tuple[int, ...]:
        return MOVE_TABLE[self.base][1]

    @property
    def quarter_turns(self) -> int:
        """Signed quarter turns about the positive axis (right-hand rule)."""
        return MOVE_TABLE[self.base][2] * self.turns

    @property
    def is_rotation(self) -> bool:
        return self.base in "xyz"

    def inverse(self) -> Move:
        return Move(self.base, 2 if self.turns == 2 else -self.turns)


def parse_move(token: str) -> Move:
    base, suffix = token[:1], token[1:]
    if base not in MOVE_TABLE or suffix not in SUFFIX_TURNS:
        raise ValueError(f"Invalid move token: {token!r}")
    return Move(base, SUFFIX_TURNS[suffix])


def parse_sequence(text: str) -> list[Move]:
    return [parse_move(token) for token in text.split()]


def format_sequence(moves: list[Move]) -> str:
    return " ".join(str(move) for move in moves)


def move_from_layer(axis: int, layer: int, quarter_turns: int) -> Move | None:
    """Single-layer move for a rotation about the positive axis; None for a full turn."""
    base = SINGLE_LAYER[(axis, layer)]
    turns = (quarter_turns * MOVE_TABLE[base][2]) % 4
    if turns == 0:
        return None
    return Move(base, -1 if turns == 3 else turns)
