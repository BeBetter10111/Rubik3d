"""Two-phase IDA* solver."""

from __future__ import annotations

import time
from collections.abc import Callable

from ..core.cube import is_solved_facelets
from ..core.moves import Move
from .cubie import (
    MOVES,
    cubies_from_facelets,
    flip_coord,
    move_cubies,
    perm_rank,
    slice_mask,
    twist_coord,
)
from .tables import N_PERM4, N_SLICE, PHASE2_MOVES, SLICE_INDEX, Tables

MAX_LENGTH = 24
MAX_PHASE2 = 10
IMPROVE_SECONDS = 0.5
TIMEOUT_SECONDS = 30.0
CHECK_INTERVAL = 2048
NO_FACE = 6


class SolverTimeout(Exception):
    pass


class SolverCancelled(Exception):
    pass


class _BudgetSpent(Exception):
    """Improvement time is over; the best solution so far is the answer."""


def _allowed(face: int, last: int) -> bool:
    # Faces are U R F D L B, so face + 3 is the opposite one. Never repeat a face, and
    # keep a single order for opposite faces, which commute.
    return face != last and face != last - 3


class _Search:
    def __init__(
        self, facelets: str, tables: Tables, should_stop: Callable[[], bool] | None
    ) -> None:
        self.start = cubies_from_facelets(facelets)
        self.tables = tables
        self.should_stop = should_stop
        self.best: list[int] | None = None
        self.limit = MAX_LENGTH
        self.nodes = 0
        self.started = time.perf_counter()
        t = tables
        phase1 = [(m, t.twist_move[m], t.flip_move[m], t.slice_move[m]) for m in range(18)]
        phase2 = [
            (m, t.corner_move[i], t.edge_move[i], t.slice_perm_move[i])
            for i, m in enumerate(PHASE2_MOVES)
        ]
        self.next1 = [[x for x in phase1 if _allowed(x[0] // 3, last)] for last in range(7)]
        self.next2 = [[x for x in phase2 if _allowed(x[0] // 3, last)] for last in range(7)]
        # "No previous face" must not be read as "previous face is the opposite of D".
        self.next1[NO_FACE], self.next2[NO_FACE] = phase1, phase2
        self.phase2_set = frozenset(PHASE2_MOVES)

    def run(self) -> list[int]:
        s = self.start
        twist, flip = twist_coord(s.co), flip_coord(s.eo)
        slice_ = SLICE_INDEX[slice_mask(s.ep)]
        t = self.tables
        depth = max(t.twist_prune[twist * N_SLICE + slice_], t.flip_prune[flip * N_SLICE + slice_])
        try:
            while depth <= self.limit:
                self.path = [0] * depth
                self._phase1(twist, flip, slice_, depth, NO_FACE)
                depth += 1
        except _BudgetSpent:
            pass
        if self.best is None:
            raise SolverTimeout
        return self.best

    def _check(self) -> None:
        if self.should_stop is not None and self.should_stop():
            raise SolverCancelled
        elapsed = time.perf_counter() - self.started
        if self.best is not None and elapsed >= IMPROVE_SECONDS:
            raise _BudgetSpent
        if elapsed >= TIMEOUT_SECONDS:
            raise SolverTimeout

    def _phase1(self, twist: int, flip: int, slice_: int, togo: int, last: int) -> None:
        if togo == 0:
            # Ending in a phase 2 move only repeats a shorter phase 1 path.
            if not self.path or self.path[-1] not in self.phase2_set:
                self._enter_phase2()
            return
        self.nodes += 1
        if self.nodes % CHECK_INTERVAL == 0:
            self._check()
        twist_prune, flip_prune = self.tables.twist_prune, self.tables.flip_prune
        rest = togo - 1
        index = len(self.path) - togo
        for move, twist_row, flip_row, slice_row in self.next1[last]:
            s = slice_row[slice_]
            tw = twist_row[twist]
            if twist_prune[tw * N_SLICE + s] > rest:
                continue
            fl = flip_row[flip]
            if flip_prune[fl * N_SLICE + s] > rest:
                continue
            self.path[index] = move
            self._phase1(tw, fl, s, rest, move // 3)
            if len(self.path) > self.limit:
                return

    def _enter_phase2(self) -> None:
        cubies = self.start
        for move in self.path:
            cubies = cubies.then(move_cubies()[move])
        corner, edge = perm_rank(cubies.cp), perm_rank(cubies.ep[:8])
        slice_perm = perm_rank(cubies.ep[8:])
        t = self.tables
        depth = max(
            t.corner_prune[corner * N_PERM4 + slice_perm], t.edge_prune[edge * N_PERM4 + slice_perm]
        )
        last = self.path[-1] // 3 if self.path else NO_FACE
        while depth <= min(MAX_PHASE2, self.limit - len(self.path)):
            tail: list[int] = []
            if self._phase2(corner, edge, slice_perm, depth, last, tail):
                self.best = self.path + tail[::-1]
                self.limit = len(self.best) - 1
                self._check()
                return
            depth += 1

    def _phase2(
        self, corner: int, edge: int, slice_perm: int, togo: int, last: int, tail: list[int]
    ) -> bool:
        if togo == 0:
            return True
        self.nodes += 1
        if self.nodes % CHECK_INTERVAL == 0:
            self._check()
        corner_prune, edge_prune = self.tables.corner_prune, self.tables.edge_prune
        rest = togo - 1
        for move, corner_row, edge_row, slice_row in self.next2[last]:
            s = slice_row[slice_perm]
            c = corner_row[corner]
            if corner_prune[c * N_PERM4 + s] > rest:
                continue
            e = edge_row[edge]
            if edge_prune[e * N_PERM4 + s] > rest:
                continue
            if self._phase2(c, e, s, rest, move // 3, tail):
                tail.append(move)
                return True
        return False


def solve(
    facelets: str, tables: Tables, should_stop: Callable[[], bool] | None = None
) -> list[Move]:
    """Solution of at most 24 moves. Raises SolverTimeout or SolverCancelled."""
    if is_solved_facelets(facelets):
        return []
    return [MOVES[i] for i in _Search(facelets, tables, should_stop).run()]
