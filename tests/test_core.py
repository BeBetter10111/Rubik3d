import pytest

from rubik3d.core.cube import SOLVED_FACELETS, Cube
from rubik3d.core.history import History
from rubik3d.core.moves import MOVE_TABLE, Move, format_sequence, parse_move, parse_sequence
from rubik3d.core.scramble import OPPOSITE, generate_scramble


@pytest.mark.parametrize("base", MOVE_TABLE)
def test_four_turns_and_inverse_are_identity(base):
    cube = Cube()
    for _ in range(4):
        cube.apply(Move(base))
    assert cube.to_list() == Cube().to_list()
    for turns in (1, -1, 2):
        cube.apply(Move(base, turns))
        assert cube.facelets() != SOLVED_FACELETS
        cube.apply(Move(base, turns).inverse())
        assert cube.to_list() == Cube().to_list()


@pytest.mark.parametrize(("sequence", "order"), [("R U", 105), ("R U R' U'", 6), ("R U'", 63)])
def test_sequence_order(sequence, order):
    cube = Cube()
    count = 0
    while count == 0 or cube.facelets() != SOLVED_FACELETS:
        cube.apply_all(sequence)
        count += 1
    assert count == order


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("M", "L' R x'"),
        ("E", "U D' y'"),
        ("S", "F' B z"),
        ("r", "L x"),
        ("u", "D y"),
        ("f", "B z"),
        ("l", "R x'"),
        ("d", "U y'"),
        ("b", "F z'"),
    ],
)
def test_equivalent_sequences(a, b):
    assert Cube().apply_all(a).facelets() == Cube().apply_all(b).facelets()


@pytest.mark.parametrize(
    ("sequence", "expected"),
    [
        ("R", "UUFUUFUUFRRRRRRRRRFFDFFDFFDDDBDDBDDBLLLLLLLLLUBBUBBUBB"),
        ("U", "UUUUUUUUUBBBRRRRRRRRRFFFFFFDDDDDDDDDFFFLLLLLLLLLBBBBBB"),
        ("F", "UUUUUULLLURRURRURRFFFFFFFFFRRRDDDDDDLLDLLDLLDBBBBBBBBB"),
        ("R U R' U'", "UULUUFUUFRRUBRRURRFFDFFUFFFDDRDDDDDDBLLLLLLLLBRRBBBBBB"),
    ],
)
def test_facelets(sequence, expected):
    assert Cube().apply_all(sequence).facelets() == expected


def test_rotated_cube_is_solved():
    cube = Cube().apply_all("x y")
    assert cube.is_solved()
    assert cube.facelets() != SOLVED_FACELETS
    assert not cube.apply_all("R").is_solved()


@pytest.mark.parametrize("token", ["", "Q", "R3", "R''", "R2'", "'", "X"])
def test_invalid_token(token):
    with pytest.raises(ValueError, match="Invalid move token"):
        parse_move(token)


def test_format_round_trip():
    text = "R U2 M' x y2 r' b"
    assert format_sequence(parse_sequence(text)) == text


def test_scramble_rules():
    for seed in range(200):
        moves = generate_scramble(seed)
        assert len(moves) == 25
        assert moves == generate_scramble(seed)
        assert not Cube().apply_all(moves).is_solved()
        faces = [m.base for m in moves]
        assert all(a != b for a, b in zip(faces, faces[1:], strict=False))
        for a, b, c in zip(faces, faces[1:], faces[2:], strict=False):
            assert not (a == c and OPPOSITE[a] == b)


def test_history():
    cube, history = Cube(), History()
    for move in parse_sequence("R U2 F' x"):
        cube.apply(move)
        history.record(move)
    end = cube.facelets()
    assert history.turn_count == 3
    while (move := history.undo()) is not None:
        cube.apply(move)
    assert cube.facelets() == SOLVED_FACELETS
    while (move := history.redo()) is not None:
        cube.apply(move)
    assert cube.facelets() == end
    history.undo()
    history.record(parse_move("L"))
    assert history.redo() is None


def test_cube_serialization():
    cube = Cube().apply_all(generate_scramble(1)).apply_all("M x")
    assert Cube.from_list(cube.to_list()).facelets() == cube.facelets()
    bad = cube.to_list()
    bad[0] = bad[1]
    for data in (bad, [], [[0] * 12] * 26, None, "abc"):
        with pytest.raises(ValueError):
            Cube.from_list(data)
