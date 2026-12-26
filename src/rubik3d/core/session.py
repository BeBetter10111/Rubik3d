"""Game rules: modes, states, timer and which actions are allowed. No I/O, no rendering."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum, auto

from .cube import Cube
from .history import History
from .moves import Move, format_sequence
from .scramble import generate_scramble

INSPECTION_SECONDS = 15.0


class Mode(Enum):
    FREE = auto()
    TIMED = auto()


class State(Enum):
    FREE = auto()
    INSPECTION = auto()
    SOLVING = auto()
    SOLVED = auto()
    AUTO_SOLVING = auto()


class Act(Enum):
    TURN = auto()
    ROTATE = auto()
    UNDO = auto()
    REDO = auto()
    SCRAMBLE = auto()
    RESET = auto()
    HINT = auto()
    SOLVE = auto()
    NEW_GAME = auto()


class Blocked(Enum):
    """Why an action is not allowed."""

    AUTO_SOLVING = auto()
    TIMED_MODE = auto()
    TIMED_ONLY = auto()
    NEED_NEW_GAME = auto()
    NOTHING_TO_UNDO = auto()
    NOTHING_TO_REDO = auto()
    ALREADY_SOLVED = auto()


@dataclass(frozen=True)
class Action:
    """A queued cube change: a move, or an undo/redo resolved when it is executed."""

    kind: Act
    move: Move | None = None
    automatic: bool = False

    @classmethod
    def of(cls, move: Move, automatic: bool = False) -> Action:
        return cls(Act.ROTATE if move.is_rotation else Act.TURN, move, automatic)


@dataclass(frozen=True)
class Result:
    time_ms: int
    turns: int
    scramble: str

    @property
    def tps(self) -> float:
        return self.turns * 1000 / self.time_ms if self.time_ms else 0.0


@dataclass
class Board:
    cube: Cube = field(default_factory=Cube)
    history: History = field(default_factory=History)
    scramble: list[Move] = field(default_factory=list)


class Session:
    def __init__(self, clock: Callable[[], float] = time.perf_counter) -> None:
        self.clock = clock
        self.mode = Mode.FREE
        self.state = State.FREE
        self.free = Board()
        self.timed = Board()
        self.result: Result | None = None
        self.inspection_limit = True
        self._inspection_start = 0.0
        self._solve_start = 0.0
        self.solution: list[Move] = []
        self.solution_index = 0
        self.paused = False

    @property
    def board(self) -> Board:
        return self.free if self.mode is Mode.FREE else self.timed

    @property
    def cube(self) -> Cube:
        return self.board.cube

    @property
    def history(self) -> History:
        return self.board.history

    @property
    def scramble_text(self) -> str:
        return format_sequence(self.board.scramble)

    @property
    def in_game(self) -> bool:
        """A timed game is under way and leaving it would lose it."""
        return self.state in (State.INSPECTION, State.SOLVING)

    def blocked(self, act: Act) -> Blocked | None:
        if self.state is State.AUTO_SOLVING:
            return Blocked.AUTO_SOLVING
        if self.mode is Mode.TIMED:
            if act is Act.NEW_GAME:
                return None
            if act not in (Act.TURN, Act.ROTATE):
                return Blocked.TIMED_MODE
            return None if self.in_game else Blocked.NEED_NEW_GAME
        if act is Act.NEW_GAME:
            return Blocked.TIMED_ONLY
        if act is Act.UNDO and not self.history.done:
            return Blocked.NOTHING_TO_UNDO
        if act is Act.REDO and not self.history.undone:
            return Blocked.NOTHING_TO_REDO
        if act in (Act.HINT, Act.SOLVE) and self.cube.is_solved():
            return Blocked.ALREADY_SOLVED
        return None

    def can(self, act: Act) -> bool:
        return self.blocked(act) is None

    def execute(self, action: Action) -> Move | None:
        """Change the cube. Returns the move applied, or None when the action is not allowed."""
        self.tick()
        if action.automatic:
            return self._execute_automatic(action)
        if not self.can(action.kind):
            return None
        if action.kind is Act.UNDO:
            move = self.history.undo()
        elif action.kind is Act.REDO:
            move = self.history.redo()
        else:
            move = action.move
            assert move is not None
            self.history.record(move)
        assert move is not None
        if self.state is State.INSPECTION and not move.is_rotation:
            self._start_solving(self.clock())
        self.cube.apply(move)
        if self.state is State.SOLVING and self.cube.is_solved():
            self._finish()
        return move

    # Timed mode

    def set_mode(self, mode: Mode) -> None:
        """Switch mode. An unfinished timed game is dropped; the free cube is kept."""
        self.stop_auto()
        self.mode = mode
        self.timed = Board()
        self.result = None
        self.state = State.FREE if mode is Mode.FREE else State.SOLVED

    def new_game(self, inspection_limit: bool = True, seed: int | None = None) -> bool:
        if not self.can(Act.NEW_GAME):
            return False
        scramble = generate_scramble(seed)
        self.timed = Board(Cube().apply_all(scramble), History(), scramble)
        self.result = None
        self.inspection_limit = inspection_limit
        self.state = State.INSPECTION
        self._inspection_start = self.clock()
        return True

    def tick(self) -> None:
        if self.state is State.INSPECTION and self.inspection_limit:
            deadline = self._inspection_start + INSPECTION_SECONDS
            if self.clock() >= deadline:
                self._start_solving(deadline)

    def _start_solving(self, at: float) -> None:
        self.state = State.SOLVING
        self._solve_start = at

    def _finish(self) -> None:
        milliseconds = round((self.clock() - self._solve_start) * 1000)
        self.result = Result(milliseconds, self.history.turn_count, self.scramble_text)
        self.state = State.SOLVED

    @property
    def inspection_left(self) -> float:
        return max(0.0, self._inspection_start + INSPECTION_SECONDS - self.clock())

    @property
    def elapsed(self) -> float:
        if self.state is State.SOLVING:
            return self.clock() - self._solve_start
        return self.result.time_ms / 1000 if self.result else 0.0

    # Free mode

    def scramble(self, seed: int | None = None) -> bool:
        if not self.can(Act.SCRAMBLE):
            return False
        moves = generate_scramble(seed)
        self.free = Board(Cube().apply_all(moves), History(), moves)
        return True

    def reset(self) -> bool:
        if not self.can(Act.RESET):
            return False
        self.free = Board()
        return True

    def start_auto(self, solution: list[Move]) -> bool:
        if not self.can(Act.SOLVE) or not solution:
            return False
        self.solution = solution
        self.solution_index = 0
        self.paused = False
        self.state = State.AUTO_SOLVING
        return True

    def stop_auto(self) -> None:
        if self.state is State.AUTO_SOLVING:
            self.state = State.FREE

    def next_auto(self) -> Action | None:
        if self.state is not State.AUTO_SOLVING:
            return None
        return Action.of(self.solution[self.solution_index], automatic=True)

    def _execute_automatic(self, action: Action) -> Move | None:
        # A leftover automatic move after Stop must not touch the cube.
        if action != self.next_auto():
            return None
        assert action.move is not None
        self.history.record(action.move)
        self.cube.apply(action.move)
        self.solution_index += 1
        if self.solution_index == len(self.solution):
            self.state = State.FREE
        return action.move
