import json

import pytest

from rubik3d.core.moves import Move, parse_sequence
from rubik3d.core.session import Board, Result
from rubik3d.storage import Settings, Stats, Storage


@pytest.fixture
def storage(tmp_path):
    return Storage(tmp_path / "thư mục dữ liệu")


def board():
    result = Board(scramble=parse_sequence("F2 L"))
    for move in parse_sequence("R U2 M' x"):
        result.cube.apply(move)
        result.history.record(move)
    result.cube.apply(result.history.undo())
    return result


def test_missing_files(storage):
    assert storage.load_settings() == Settings()
    assert storage.load_board().cube.is_solved()
    assert storage.load_stats().solves == []
    assert not storage.directory.exists()


def test_round_trip(storage):
    settings = Settings(turn_ms=200, palette="colorblind", face_labels=True, font_size=20)
    storage.save_settings(settings)
    assert storage.load_settings() == settings

    saved = board()
    storage.save_board(saved)
    loaded = storage.load_board()
    assert loaded.cube.facelets() == saved.cube.facelets()
    assert loaded.history.done == saved.history.done
    assert loaded.history.undone == [Move("x")]
    assert loaded.scramble == saved.scramble

    stats = Stats()
    assert stats.add(Result(9000, 50, "R U"))
    assert not stats.add(Result(9500, 40, "R U"))
    storage.save_stats(stats)
    assert storage.load_stats().solves == stats.solves
    assert not list(storage.directory.glob("*.tmp"))


@pytest.mark.parametrize(
    "content",
    [b"", b"{oops", b"\xff\xfe\x00", b"[]", b"null", b'{"schema_version": 99}', b"{}"],
)
def test_corrupt_or_wrong_version(storage, content):
    storage.directory.mkdir()
    loaders = {
        "settings.json": storage.load_settings,
        "session.json": storage.load_board,
        "stats.json": storage.load_stats,
    }
    for name, load in loaders.items():
        (storage.directory / name).write_bytes(content)
        load()
        assert not (storage.directory / name).exists()
        assert (storage.directory / f"{name}.corrupt").read_bytes() == content
    assert storage.load_settings() == Settings()


@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("session.json", {"cube": [[0] * 12] * 26, "done": "", "undone": "", "scramble": ""}),
        ("session.json", {"cube": Board().cube.to_list(), "done": 5, "undone": "", "scramble": ""}),
        ("session.json", {"cube": Board().cube.to_list(), "done": "Q"}),
        ("stats.json", {"solves": [{"time_ms": 1}]}),
        ("stats.json", {"solves": [{"date": "x", "time_ms": 1, "turns": 1, "scramble": ""}]}),
        ("stats.json", {"solves": 3}),
    ],
)
def test_bad_content(storage, name, data):
    storage.directory.mkdir()
    (storage.directory / name).write_text(json.dumps({"schema_version": 1, **data}))
    assert storage.load_board().cube.is_solved()
    assert storage.load_stats().solves == []
    assert (storage.directory / f"{name}.corrupt").exists()


def test_settings_values_are_checked():
    data = {"turn_ms": 9999, "palette": "neon", "font_size": "big", "inspection": 1, "extra": 1}
    assert Settings.from_dict(data) == Settings(turn_ms=400)
    assert Settings.from_dict({"mouse_sensitivity": 2}).mouse_sensitivity == 2.0


def test_statistics():
    stats = Stats()
    assert stats.best_ms is None
    for ms in (50, 10, 20, 30, 40):
        assert stats.average_of_5_ms is None
        stats.add(Result(ms * 1000, 1, ""))
    assert stats.best_ms == 10_000
    assert stats.average_of_5_ms == 30_000
    for _ in range(20):
        stats.add(Result(60_000, 1, ""))
    assert len(stats.recent) == 20
    assert stats.recent[0].time_ms == 60_000
