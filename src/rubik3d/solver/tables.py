"""Move and pruning tables, generated with numpy and cached on disk."""

from __future__ import annotations

import logging
import os
import zipfile
from dataclasses import dataclass
from itertools import combinations, permutations
from pathlib import Path

import numpy as np

from .cubie import MOVES, move_cubies

TABLE_VERSION = 1
CACHE_NAME = "solver_tables.npz"
N_TWIST, N_FLIP, N_SLICE = 2187, 2048, 495
N_PERM8, N_PERM4 = 40320, 24
PHASE2_MOVES = [i for i, m in enumerate(MOVES) if m.base in "UD" or m.turns == 2]

SLICE_MASKS = sorted(sum(1 << i for i in slots) for slots in combinations(range(12), 4))
SLICE_INDEX = {mask: i for i, mask in enumerate(SLICE_MASKS)}
SOLVED_SLICE = SLICE_INDEX[0b1111 << 8]

SHAPES = {
    "twist_move": (18, N_TWIST),
    "flip_move": (18, N_FLIP),
    "slice_move": (18, N_SLICE),
    "corner_move": (10, N_PERM8),
    "edge_move": (10, N_PERM8),
    "slice_perm_move": (10, N_PERM4),
    "twist_prune": (N_TWIST * N_SLICE,),
    "flip_prune": (N_FLIP * N_SLICE,),
    "corner_prune": (N_PERM8 * N_PERM4,),
    "edge_prune": (N_PERM8 * N_PERM4,),
}


def _orientation_moves(count: int, pieces: int, base: int, corners: bool) -> np.ndarray:
    weights = base ** np.arange(pieces - 2, -1, -1)
    states = np.arange(count)[:, None] // weights % base
    states = np.hstack([states, (-states.sum(axis=1, keepdims=True)) % base])
    rows = []
    for move in move_cubies():
        perm, delta = (move.cp, move.co) if corners else (move.ep, move.eo)
        moved = (states[:, perm] + np.array(delta)) % base
        rows.append(moved[:, :-1] @ weights)
    return np.array(rows, dtype=np.int32)


def _slice_moves() -> np.ndarray:
    masks = np.array(SLICE_MASKS)
    occupied = masks[:, None] >> np.arange(12) & 1
    rows = [
        np.searchsorted(masks, occupied[:, move.ep] @ (1 << np.arange(12)))
        for move in move_cubies()
    ]
    return np.array(rows, dtype=np.int32)


def _rank_rows(perms: np.ndarray) -> np.ndarray:
    n = perms.shape[1]
    rank = np.zeros(len(perms), dtype=np.int64)
    for i in range(n):
        rank = rank * (n - i) + (perms[:, i + 1 :] < perms[:, i : i + 1]).sum(axis=1)
    return rank


def _perm_moves(slots: list[tuple[int, ...]]) -> np.ndarray:
    states = np.array(list(permutations(range(len(slots[0])))))
    return np.array([_rank_rows(states[:, slot]) for slot in slots], dtype=np.int32)


def _pruning(move_a: np.ndarray, move_b: np.ndarray, start: tuple[int, int]) -> np.ndarray:
    """Breadth-first distances over the product of two coordinates."""
    size_b = move_b.shape[1]
    distance = np.full(move_a.shape[1] * size_b, 255, dtype=np.uint8)
    frontier = np.array([start[0] * size_b + start[1]])
    distance[frontier] = depth = 0
    while len(frontier):
        depth += 1
        a, b = np.divmod(frontier, size_b)
        found = np.zeros(len(distance), dtype=bool)
        for row_a, row_b in zip(move_a, move_b, strict=True):
            found[row_a[a].astype(np.int64) * size_b + row_b[b]] = True
        frontier = np.flatnonzero(found & (distance == 255))
        distance[frontier] = depth
    return distance


def generate() -> dict[str, np.ndarray]:
    phase2 = [move_cubies()[i] for i in PHASE2_MOVES]
    arrays = {
        "twist_move": _orientation_moves(N_TWIST, 8, 3, corners=True),
        "flip_move": _orientation_moves(N_FLIP, 12, 2, corners=False),
        "slice_move": _slice_moves(),
        "corner_move": _perm_moves([m.cp for m in phase2]),
        "edge_move": _perm_moves([m.ep[:8] for m in phase2]),
        "slice_perm_move": _perm_moves([tuple(p - 8 for p in m.ep[8:]) for m in phase2]),
    }
    solved = (0, SOLVED_SLICE)
    arrays["twist_prune"] = _pruning(arrays["twist_move"], arrays["slice_move"], solved)
    arrays["flip_prune"] = _pruning(arrays["flip_move"], arrays["slice_move"], solved)
    slice_perm = arrays["slice_perm_move"]
    arrays["corner_prune"] = _pruning(arrays["corner_move"], slice_perm, (0, 0))
    arrays["edge_prune"] = _pruning(arrays["edge_move"], slice_perm, (0, 0))
    return arrays


@dataclass(frozen=True)
class Tables:
    """Plain lists and bytes: indexing numpy arrays from a Python loop is far slower."""

    twist_move: list[list[int]]
    flip_move: list[list[int]]
    slice_move: list[list[int]]
    corner_move: list[list[int]]
    edge_move: list[list[int]]
    slice_perm_move: list[list[int]]
    twist_prune: bytes
    flip_prune: bytes
    corner_prune: bytes
    edge_prune: bytes


def _to_tables(arrays: dict[str, np.ndarray]) -> Tables:
    return Tables(
        **{k: a.tobytes() if a.dtype == np.uint8 else a.tolist() for k, a in arrays.items()}
    )


def _read_cache(path: Path) -> dict[str, np.ndarray] | None:
    try:
        with np.load(path, allow_pickle=False) as data:
            if int(data["version"]) != TABLE_VERSION:
                return None
            arrays = {name: data[name] for name in SHAPES}
    except FileNotFoundError:
        return None
    except (OSError, ValueError, KeyError, EOFError, zipfile.BadZipFile) as error:
        logging.warning("Solver cache unreadable, rebuilding: %s", error)
        return None
    for name, shape in SHAPES.items():
        kind = np.uint8 if name.endswith("prune") else np.int32
        if arrays[name].shape != shape or arrays[name].dtype != kind:
            return None
    return arrays


def load_tables(directory: Path | None = None) -> Tables:
    """Load from cache, or generate and cache. Without a directory nothing touches the disk."""
    if directory is None:
        return _to_tables(generate())
    path = directory / CACHE_NAME
    arrays = _read_cache(path)
    if arrays is None:
        arrays = generate()
        temporary = path.with_name(f"solver_tables.{os.getpid()}.tmp.npz")
        try:
            directory.mkdir(parents=True, exist_ok=True)
            np.savez(temporary, version=TABLE_VERSION, **arrays)
            os.replace(temporary, path)
        except OSError as error:
            logging.warning("Cannot cache solver tables: %s", error)
    return _to_tables(arrays)
