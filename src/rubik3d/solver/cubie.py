"""Facelet string to cubie level, and coordinates of the two-phase algorithm."""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache

from ..core.cube import FACES, Cube
from ..core.moves import Move

# URF UFL ULB UBR DFR DLF DBL DRB
CORNERS = [
    (8, 9, 20),
    (6, 18, 38),
    (0, 36, 47),
    (2, 45, 11),
    (29, 26, 15),
    (27, 44, 24),
    (33, 53, 42),
    (35, 17, 51),
]
# UR UF UL UB DR DF DL DB FR FL BL BR
EDGES = [
    (5, 10),
    (7, 19),
    (3, 37),
    (1, 46),
    (32, 16),
    (28, 25),
    (30, 43),
    (34, 52),
    (23, 12),
    (21, 41),
    (50, 39),
    (48, 14),
]
CORNER_COLORS = [tuple(FACES[i // 9] for i in corner) for corner in CORNERS]
EDGE_COLORS = [tuple(FACES[i // 9] for i in edge) for edge in EDGES]


@dataclass(frozen=True)
class Cubies:
    """cp[i]/ep[i]: piece now in slot i; co/eo: its twist/flip."""

    cp: tuple[int, ...]
    co: tuple[int, ...]
    ep: tuple[int, ...]
    eo: tuple[int, ...]

    def then(self, move: Cubies) -> Cubies:
        return Cubies(
            tuple(self.cp[i] for i in move.cp),
            tuple((self.co[i] + o) % 3 for i, o in zip(move.cp, move.co, strict=True)),
            tuple(self.ep[i] for i in move.ep),
            tuple((self.eo[i] + o) % 2 for i, o in zip(move.ep, move.eo, strict=True)),
        )


def normalize(facelets: str) -> str:
    """Rename colors after the face whose center they are on (slice moves shift centers)."""
    if len(facelets) != 54:
        raise ValueError("Facelet string must have 54 characters")
    centers = {facelets[9 * i + 4]: face for i, face in enumerate(FACES)}
    if len(centers) != 6 or set(facelets) - set(centers):
        raise ValueError("Invalid facelet string")
    return "".join(centers[c] for c in facelets)


def _identify(
    facelets: str, slots: list[tuple[int, ...]], colors: list[tuple[str, ...]]
) -> tuple[tuple[int, ...], tuple[int, ...]]:
    pieces, orientations = [], []
    for slot in slots:
        seen = tuple(facelets[i] for i in slot)
        for turn in range(len(slot)):
            rolled = seen[turn:] + seen[:turn]
            if rolled in colors:
                pieces.append(colors.index(rolled))
                orientations.append(turn)
                break
        else:
            raise ValueError(f"Impossible piece: {seen}")
    if len(set(pieces)) != len(slots):
        raise ValueError("Duplicate piece")
    return tuple(pieces), tuple(orientations)


def cubies_from_facelets(facelets: str) -> Cubies:
    facelets = normalize(facelets)
    return Cubies(
        *_identify(facelets, CORNERS, CORNER_COLORS), *_identify(facelets, EDGES, EDGE_COLORS)
    )


MOVES = [Move(face, turns) for face in FACES for turns in (1, 2, -1)]


@cache
def move_cubies() -> list[Cubies]:
    """The 18 face moves, derived from the cube model rather than typed in."""
    result = []
    for move in MOVES:
        cube = Cube()
        cube.apply(move)
        result.append(cubies_from_facelets(cube.facelets()))
    return result


def twist_coord(co: tuple[int, ...]) -> int:
    value = 0
    for orientation in co[:7]:
        value = value * 3 + orientation
    return value


def flip_coord(eo: tuple[int, ...]) -> int:
    value = 0
    for orientation in eo[:11]:
        value = value * 2 + orientation
    return value


def slice_mask(ep: tuple[int, ...]) -> int:
    """Bit i is set when slot i holds one of the four middle-slice edges."""
    return sum(1 << i for i, piece in enumerate(ep) if piece >= 8)


def perm_rank(perm: tuple[int, ...]) -> int:
    """Lexicographic rank, matching itertools.permutations order."""
    rank, n = 0, len(perm)
    for i, value in enumerate(perm):
        rank = rank * (n - i) + sum(other < value for other in perm[i + 1 :])
    return rank
