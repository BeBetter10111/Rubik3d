import random
import time

import numpy as np
import pytest

from rubik3d.core.cube import Cube
from rubik3d.core.moves import MOVE_TABLE, Move, parse_sequence
from rubik3d.solver.cubie import cubies_from_facelets
from rubik3d.solver.path import SolutionPath
from rubik3d.solver.tables import CACHE_NAME, load_tables
from rubik3d.solver.two_phase import SolverCancelled, solve
from rubik3d.solver.worker import SolverClient, Status


@pytest.fixture(scope="session")
def tables():
    return load_tables()


def random_cube(seed: int) -> Cube:
    rng = random.Random(seed)
    bases = list(MOVE_TABLE)
    return Cube().apply_all([Move(rng.choice(bases), rng.choice((1, -1, 2))) for _ in range(40)])


# Four independent groups, so they can run in parallel: pytest -k group0, ...
@pytest.mark.parametrize("seed", range(100), ids=lambda s: f"group{s % 4}-{s}")
def test_random_cubes(tables, seed):
    cube = random_cube(seed)
    moves = solve(cube.facelets(), tables)
    assert len(moves) <= 24
    assert all(move.base in "URFDLB" for move in moves)
    assert cube.apply_all(moves).is_solved()


def test_solved_cube(tables):
    assert solve(Cube().facelets(), tables) == []
    assert solve(Cube().apply_all("x y").facelets(), tables) == []


@pytest.mark.parametrize("sequence", ["R", "R U", "R U F'", "R U F' L2", "R U F' L2 D B"])
def test_short_scrambles_get_short_solutions(tables, sequence):
    inverse = [m.inverse() for m in reversed(parse_sequence(sequence))]
    moves = solve(Cube().apply_all(sequence).facelets(), tables)
    assert len(moves) == len(inverse)
    if sequence == "R":
        assert moves == parse_sequence("R'")


def test_cancel(tables):
    with pytest.raises(SolverCancelled):
        solve(random_cube(1).facelets(), tables, should_stop=lambda: True)


def test_invalid_facelets():
    good = Cube().facelets()
    for bad in ("", "U" * 54, good[:-1], "R" + good[1:]):
        with pytest.raises(ValueError):
            cubies_from_facelets(bad)


def test_table_cache(tmp_path, tables):
    assert load_tables(tmp_path) == tables
    path = tmp_path / CACHE_NAME
    assert load_tables(tmp_path) == tables  # read back
    path.write_bytes(b"garbage")
    assert load_tables(tmp_path) == tables
    np.savez(path, version=999)
    assert load_tables(tmp_path) == tables
    with np.load(path) as data:
        assert int(data["version"]) == 1
    assert [p.name for p in tmp_path.iterdir()] == [CACHE_NAME]


def test_solution_path():
    cube = Cube().apply_all("R2 U")
    path = SolutionPath(cube, parse_sequence("U' R2"))
    assert str(path.next_move(cube.facelets())) == "U'"
    cube.apply_all("U'")
    assert str(path.next_move(cube.facelets())) == "R2"
    assert path.next_move(cube.apply_all("F").facelets()) is None
    with pytest.raises(ValueError):
        SolutionPath(Cube().apply_all("R"), parse_sequence("U"))


def wait_result(client, seconds=20.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if (result := client.poll()) is not None:
            return result
        time.sleep(0.01)
    raise AssertionError("no result")


def test_worker_process(tmp_path):
    client = SolverClient(tmp_path)
    try:
        client.submit(random_cube(1).facelets())
        client.cancel()
        client.submit(random_cube(2).facelets())
        cube = Cube().apply_all("R")
        client.submit(cube.facelets())  # replaces the previous job
        result = wait_result(client)
        assert (result.status, result.moves) == (Status.OK, parse_sequence("R'"))
        assert result.facelets == cube.facelets()
        client.submit("nonsense")
        assert wait_result(client).status is Status.ERROR

        # Killed while idle, then killed while still starting up
        client.process.kill()
        client.process.join()
        client.submit(cube.facelets())
        client.process.kill()
        assert wait_result(client).status is Status.ERROR
        client.submit(cube.facelets())
        assert wait_result(client).status is Status.OK
    finally:
        client.close()
    assert not client.process.is_alive()
