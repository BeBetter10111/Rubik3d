"""JSON files in the user data directory."""

from __future__ import annotations

import json
import logging
import os
import sys
from dataclasses import asdict, dataclass, fields
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .core.cube import Cube
from .core.history import History
from .core.moves import format_sequence, parse_sequence
from .core.session import Board, Result

SCHEMA_VERSION = 1


def user_data_dir() -> Path:
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA")
        return (Path(base) if base else Path.home() / "AppData" / "Local") / "Rubik3D"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Rubik3D"
    return Path.home() / ".local" / "share" / "rubik3d"


# name -> allowed (min, max) for numbers, or the set of allowed strings
LIMITS: dict[str, Any] = {
    "turn_ms": (50, 400),
    "palette": {"standard", "colorblind"},
    "font_size": (14, 22),
    "mouse_sensitivity": (0.3, 3.0),
    "window_width": (900, 10000),
    "window_height": (600, 10000),
}


@dataclass
class Settings:
    turn_ms: int = 150
    palette: str = "standard"
    face_labels: bool = False
    inspection: bool = True
    font_size: int = 18
    mouse_sensitivity: float = 1.0
    panel_open: bool = True
    window_width: int = 1280
    window_height: int = 800

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Settings:
        """Unknown keys are ignored; a value of the wrong type or range keeps its default."""
        settings = cls()
        for item in fields(cls):
            value, default = data.get(item.name), getattr(settings, item.name)
            if isinstance(default, float) and type(value) is int:
                value = float(value)
            if type(value) is not type(default):
                continue
            limit = LIMITS.get(item.name)
            if isinstance(limit, set) and value not in limit:
                continue
            if isinstance(limit, tuple):
                if value != value:  # NaN
                    continue
                value = min(max(value, limit[0]), limit[1])
            setattr(settings, item.name, value)
        return settings


@dataclass(frozen=True)
class Solve:
    date: str  # UTC, ISO 8601
    time_ms: int
    turns: int
    scramble: str


class Stats:
    def __init__(self, solves: list[Solve] | None = None) -> None:
        self.solves = solves or []

    def add(self, result: Result) -> bool:
        """Store a finished game. Returns True when it is a new best time."""
        previous = self.best_ms
        date = datetime.now(UTC).isoformat(timespec="seconds")
        self.solves.append(Solve(date, result.time_ms, result.turns, result.scramble))
        return previous is None or result.time_ms < previous

    @property
    def best_ms(self) -> int | None:
        return min((s.time_ms for s in self.solves), default=None)

    @property
    def average_of_5_ms(self) -> int | None:
        """Last five games without the best and the worst."""
        if len(self.solves) < 5:
            return None
        return round(sum(sorted(s.time_ms for s in self.solves[-5:])[1:4]) / 3)

    @property
    def recent(self) -> list[Solve]:
        return self.solves[-20:][::-1]


class Storage:
    def __init__(self, directory: Path) -> None:
        self.directory = directory

    def _write(self, name: str, data: dict[str, Any]) -> None:
        path = self.directory / name
        temporary = path.with_suffix(".tmp")
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            text = json.dumps({"schema_version": SCHEMA_VERSION, **data}, ensure_ascii=False)
            temporary.write_text(text, encoding="utf-8")
            os.replace(temporary, path)
        except OSError:
            logging.exception("Cannot save %s", path)

    def _read(self, name: str) -> dict[str, Any] | None:
        path = self.directory / name
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        except (OSError, ValueError, RecursionError) as error:
            self._quarantine(name, error)
            return None
        if not isinstance(data, dict) or data.get("schema_version") != SCHEMA_VERSION:
            self._quarantine(name, "unsupported schema_version")
            return None
        return data

    def _quarantine(self, name: str, reason: object) -> None:
        path = self.directory / name
        logging.warning("%s is not usable (%s), using defaults", path, reason)
        try:
            os.replace(path, path.with_name(name + ".corrupt"))
        except OSError:
            logging.exception("Cannot rename %s", path)

    def load_settings(self) -> Settings:
        return Settings.from_dict(self._read("settings.json") or {})

    def save_settings(self, settings: Settings) -> None:
        self._write("settings.json", asdict(settings))

    def load_board(self) -> Board:
        data = self._read("session.json")
        if data is None:
            return Board()
        try:
            return Board(
                Cube.from_list(data["cube"]),
                History(parse_sequence(data["done"]), parse_sequence(data["undone"])),
                parse_sequence(data["scramble"]),
            )
        except (KeyError, ValueError, TypeError, AttributeError, OverflowError) as error:
            self._quarantine("session.json", error)
            return Board()

    def save_board(self, board: Board) -> None:
        self._write(
            "session.json",
            {
                "cube": board.cube.to_list(),
                "done": format_sequence(board.history.done),
                "undone": format_sequence(board.history.undone),
                "scramble": format_sequence(board.scramble),
            },
        )

    def load_stats(self) -> Stats:
        data = self._read("stats.json")
        if data is None:
            return Stats()
        try:
            solves = [Solve(**item) for item in data["solves"]]
            for s in solves:
                if type(s.time_ms) is not int or type(s.turns) is not int or s.time_ms < 0:
                    raise ValueError("bad solve entry")
                if not isinstance(s.scramble, str):
                    raise ValueError("bad scramble")
                datetime.fromisoformat(s.date)
        except (KeyError, ValueError, TypeError) as error:
            self._quarantine("stats.json", error)
            return Stats()
        return Stats(solves)

    def save_stats(self, stats: Stats) -> None:
        self._write("stats.json", {"solves": [asdict(s) for s in stats.solves]})
