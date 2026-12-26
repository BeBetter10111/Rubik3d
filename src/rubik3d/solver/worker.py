"""Solver in a separate process: pure Python search would hold the GIL and stall rendering."""

from __future__ import annotations

import logging
import multiprocessing as mp
from dataclasses import dataclass
from enum import Enum, auto
from multiprocessing.connection import Connection
from pathlib import Path

from ..core.moves import Move, format_sequence, parse_sequence


class Status(Enum):
    OK = auto()
    TIMEOUT = auto()
    ERROR = auto()


@dataclass(frozen=True)
class SolveResult:
    facelets: str
    status: Status
    moves: list[Move]


def _worker_main(conn: Connection, cache_dir: Path | None) -> None:
    from .tables import load_tables
    from .two_phase import SolverCancelled, SolverTimeout, solve

    try:
        tables = load_tables(cache_dir)
        conn.send(None)  # ready
        while True:
            job = conn.recv()
            if job is None:  # cancel request for a job that already ended
                continue
            number, facelets = job
            try:
                # Any new message, or the parent going away, ends the current search.
                moves = solve(facelets, tables, should_stop=conn.poll)
                conn.send((number, Status.OK, format_sequence(moves)))
            except SolverCancelled:
                continue
            except SolverTimeout:
                conn.send((number, Status.TIMEOUT, ""))
            except ValueError as error:
                conn.send((number, Status.ERROR, str(error)))
    except (EOFError, OSError, KeyboardInterrupt):
        return  # the app closed its end of the pipe


class SolverClient:
    def __init__(self, cache_dir: Path | None) -> None:
        self.cache_dir = cache_dir
        self.ready = False
        self.pending: str | None = None  # facelets being solved
        self._job = 0
        self._start()

    def _start(self) -> None:
        context = mp.get_context("spawn")
        self._conn, child = context.Pipe()
        self.process = context.Process(
            target=_worker_main, args=(child, self.cache_dir), daemon=True, name="rubik3d-solver"
        )
        self.process.start()
        # Keep only the child's copy open, so each side notices when the other dies.
        child.close()
        self.ready = False

    def submit(self, facelets: str) -> None:
        self._job += 1
        if not self.process.is_alive():
            self._restart()
        self.pending = facelets
        self._send((self._job, facelets))

    def cancel(self) -> None:
        if self.pending is not None:
            self.pending = None
            self._send(None)

    def _send(self, message: tuple[int, str] | None) -> None:
        try:
            self._conn.send(message)
        except OSError:
            logging.warning("Solver process is gone")  # poll() reports it

    def poll(self) -> SolveResult | None:
        # Read this first: anything sent before the process died is still delivered below.
        alive = self.process.is_alive()
        try:
            while self._conn.poll():
                message = self._conn.recv()
                if message is None:
                    self.ready = True
                    continue
                number, status, text = message
                if number != self._job or self.pending is None:
                    continue  # answer to a cancelled or replaced job
                facelets, self.pending = self.pending, None
                if status is Status.ERROR:
                    logging.error("Solver rejected %s: %s", facelets, text)
                    return SolveResult(facelets, status, [])
                return SolveResult(facelets, status, parse_sequence(text))
        except (EOFError, OSError):
            alive = False
        # Restarting waits for the next submit(), so a solver that always crashes
        # cannot make the app spawn processes in a loop.
        if not alive and self.pending is not None:
            logging.error("Solver process died")
            facelets, self.pending = self.pending, None
            return SolveResult(facelets, Status.ERROR, [])
        return None

    def _restart(self) -> None:
        self.close()
        self._start()

    def close(self) -> None:
        self._conn.close()
        self.process.join(timeout=0.5)
        if self.process.is_alive():
            self.process.terminate()
            self.process.join(timeout=2)
