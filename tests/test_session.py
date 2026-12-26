import pytest

from rubik3d.core.cube import Cube
from rubik3d.core.moves import Move, format_sequence, parse_sequence
from rubik3d.core.scramble import generate_scramble
from rubik3d.core.session import Act, Action, Blocked, Mode, Session, State


class Clock:
    now = 100.0

    def __call__(self):
        return self.now


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def session(clock):
    return Session(clock)


def turn(session, text):
    return [session.execute(Action.of(m)) for m in parse_sequence(text)]


def solution(seed):
    return [m.inverse() for m in reversed(generate_scramble(seed))]


def allowed(session):
    return {act for act in Act if session.can(act)}


def start_game(session, **kwargs):
    session.set_mode(Mode.TIMED)
    assert session.new_game(seed=1, **kwargs)


def test_free_permissions(session):
    assert allowed(session) == {Act.TURN, Act.ROTATE, Act.SCRAMBLE, Act.RESET}
    assert session.blocked(Act.HINT) is Blocked.ALREADY_SOLVED
    turn(session, "R")
    assert allowed(session) == set(Act) - {Act.REDO, Act.NEW_GAME}
    session.execute(Action(Act.UNDO))
    assert session.can(Act.REDO)
    assert session.blocked(Act.UNDO) is Blocked.NOTHING_TO_UNDO


def test_scramble_and_reset_clear_history(session):
    turn(session, "R U")
    assert session.scramble(seed=3)
    assert not session.history.done
    assert Cube().apply_all(session.scramble_text).facelets() == session.cube.facelets()
    turn(session, "R")
    session.execute(Action(Act.UNDO))
    assert session.reset()
    assert session.cube.is_solved()
    assert not session.history.undone
    assert session.scramble_text == ""


def test_timed_waits_for_new_game(session):
    session.set_mode(Mode.TIMED)
    assert session.state is State.SOLVED
    assert session.result is None
    assert allowed(session) == {Act.NEW_GAME}
    assert session.blocked(Act.TURN) is Blocked.NEED_NEW_GAME
    assert turn(session, "R") == [None]
    assert not session.scramble()
    assert not session.reset()


def test_timed_locks_undo_hint_solve(session):
    start_game(session)
    for text in ("", "R"):
        turn(session, text)
        assert allowed(session) == {Act.TURN, Act.ROTATE, Act.NEW_GAME}
        assert session.blocked(Act.UNDO) is Blocked.TIMED_MODE
        assert session.execute(Action(Act.UNDO)) is None
        assert not session.start_auto([Move("R")])


def test_inspection_rotation_then_first_turn_starts_clock(session, clock):
    start_game(session)
    clock.now += 4
    turn(session, "x y")
    assert session.state is State.INSPECTION
    assert session.inspection_left == pytest.approx(11)
    turn(session, "R")
    assert session.state is State.SOLVING
    clock.now += 2
    assert session.elapsed == pytest.approx(2)


def test_inspection_timeout_starts_clock(session, clock):
    start_game(session)
    clock.now += 14.9
    session.tick()
    assert session.state is State.INSPECTION
    clock.now += 1.1
    session.tick()
    assert session.state is State.SOLVING
    assert session.elapsed == pytest.approx(1.0)  # counted from the deadline, not the tick


def test_inspection_without_limit(session, clock):
    start_game(session, inspection_limit=False)
    clock.now += 1000
    session.tick()
    assert session.state is State.INSPECTION


def test_finish(session, clock):
    start_game(session)
    turn(session, "y")  # not counted
    turn(session, "y'")
    moves = solution(1)
    for i, move in enumerate(moves):
        session.execute(Action.of(move))
        if i < len(moves) - 1:
            clock.now += 0.5
    assert session.state is State.SOLVED
    assert session.result.time_ms == 12000
    assert session.result.turns == 25
    assert session.result.tps == pytest.approx(25 / 12)
    assert session.result.scramble == format_sequence(generate_scramble(1))
    clock.now += 50
    assert session.elapsed == pytest.approx(12)
    assert turn(session, "R") == [None]
    assert session.new_game(seed=2)
    assert session.result is None


def test_leaving_game_keeps_free_cube(session):
    turn(session, "R U")
    free = session.cube.facelets()
    start_game(session)
    assert session.in_game
    session.set_mode(Mode.FREE)
    assert session.state is State.FREE
    assert session.cube.facelets() == free
    assert format_sequence(session.history.done) == "R U"
    session.set_mode(Mode.TIMED)
    assert session.state is State.SOLVED
    assert session.cube.is_solved()


def test_auto_solve(session):
    turn(session, "R U")
    assert session.start_auto(parse_sequence("U' R'"))
    assert session.state is State.AUTO_SOLVING
    assert allowed(session) == set()
    assert turn(session, "F") == [None]
    session.execute(session.next_auto())
    assert session.state is State.AUTO_SOLVING
    session.execute(session.next_auto())
    assert session.state is State.FREE
    assert session.cube.is_solved()
    assert session.history.turn_count == 4
    session.execute(Action(Act.UNDO))
    assert not session.cube.is_solved()


def test_stale_automatic_move_after_stop(session):
    turn(session, "R U")
    session.start_auto(parse_sequence("U' R'"))
    stale = session.next_auto()
    session.stop_auto()
    assert session.state is State.FREE
    before = session.cube.facelets()
    assert session.execute(stale) is None
    assert session.cube.facelets() == before
    assert session.next_auto() is None


def test_new_game_only_in_timed_mode(session):
    assert session.blocked(Act.NEW_GAME) is Blocked.TIMED_ONLY
    assert not session.new_game()
